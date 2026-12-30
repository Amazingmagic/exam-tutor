"""后台 worker：错题讲解生成、知识点失败重试与启动恢复。"""
from __future__ import annotations

import itertools
import json
import logging
import queue
import threading
import time

from . import figures, knowledge, llm, llm_schemas, prompts, store
from .store import knowledge as knowledge_store
from .store import mistakes as mistakes_store
from .store import training as training_store

logger = logging.getLogger(__name__)

EXPLAIN_BATCH = 4

_explain_q: queue.PriorityQueue = queue.PriorityQueue()
_seq = itertools.count()
_started = False
_start_lock = threading.Lock()
_stop = threading.Event()
_threads: list[threading.Thread] = []


def start() -> None:
    global _started, _threads, _stop
    with _start_lock:
        if _started:
            return
        _stop = threading.Event()
        _threads = []
        explain_thread = threading.Thread(target=_explain_worker, name="explain-worker", daemon=True)
        explain_thread.start()
        _threads.append(explain_thread)
        retry_thread = threading.Thread(target=_kp_retry_worker, name="kp-retry-worker", daemon=True)
        retry_thread.start()
        _threads.append(retry_thread)
        _started = True
        logger.info("后台 worker 已启动：explain=1 kp-retry=1")


def stop(timeout: float = 10.0) -> None:
    global _started, _threads
    with _start_lock:
        if not _started:
            return
        _stop.set()
        deadline = time.monotonic() + timeout
        for thread in _threads:
            thread.join(max(0.0, deadline - time.monotonic()))
        _threads = []
        _started = False
        logger.info("后台 worker 已停止")


def resume_pending() -> None:
    training_store.mark_stale_generating_failed()
    for mistake_id in mistakes_store.reset_stale_explanations():
        _explain_q.put((1, next(_seq), mistake_id))


def enqueue_explanations(mistake_ids: list[int], priority: int = 1) -> list[int]:
    queued = mistakes_store.queue_explanations(mistake_ids)
    for mistake_id in queued:
        _explain_q.put((priority, next(_seq), mistake_id))
    return queued


def _explain_worker() -> None:
    while not _stop.is_set():
        try:
            prio, _, mistake_id = _explain_q.get(timeout=0.2)
        except queue.Empty:
            continue
        batch = [mistake_id]
        deferred = []
        while len(batch) < EXPLAIN_BATCH:
            try:
                item = _explain_q.get_nowait()
            except queue.Empty:
                break
            if item[0] == prio:
                batch.append(item[2])
            else:
                deferred.append(item)
        for item in deferred:
            _explain_q.put(item)
            _explain_q.task_done()
        try:
            _process_explain_batch(batch)
        except Exception:  # noqa: BLE001
            logger.exception("讲解批处理失败 mistakes=%s", batch)
        finally:
            for _ in batch:
                _explain_q.task_done()


def _process_explain_batch(mistake_ids: list[int]) -> None:
    targets: list[dict] = []
    for mistake_id in mistake_ids:
        current = mistakes_store.raw_mistake(mistake_id)
        if not current or current.get("explain_state") != "queued":
            continue
        mistakes_store.set_explain_state(mistake_id, "generating")
        targets.append(current)
    if not targets:
        return

    materials = store.list_materials()
    used_material_ids: set[int] = set()
    enriched: list[dict] = []
    for item in targets:
        material = store.pick_material(materials, exclude_ids=used_material_ids) if materials else None
        if material:
            used_material_ids.add(int(material["id"]))
        kp = knowledge_store.get_knowledge_point(int(item["knowledge_point_id"]))
        enriched.append({
            **item,
            "material": material,
            "knowledge_point_definition": (kp or {}).get("definition") or "",
        })

    try:
        res = llm.deepseek_json(prompts.explain_system(), prompts.explain_user(enriched))
        by_id = llm_schemas.validate_explanations(res)
    except Exception:  # noqa: BLE001
        logger.exception("讲解模型调用失败 mistakes=%s", mistake_ids)
        for item in targets:
            mistakes_store.fail_explanation(int(item["id"]), int(item["revision"]))
        return

    for item in targets:
        mistake_id = int(item["id"])
        revision = int(item["revision"])
        try:
            exp = by_id.get(str(mistake_id)) or by_id.get(mistake_id)  # type: ignore[arg-type]
            if exp is None:
                raise ValueError("模型未返回该题讲解")
            exp = dict(exp)
            exp["knowledge_point"] = item.get("knowledge_point") or "未分类"
            if isinstance(exp.get("examples"), list):
                figures.attach_figure_svgs(
                    exp["examples"], item.get("figure_description"), item.get("stem") or "",
                )
            if (item.get("figure_description") or "").strip() and not (item.get("figure_svg") or "").strip():
                try:
                    figures.ensure_mistake_figure(mistake_id, item)
                except Exception:  # noqa: BLE001
                    logger.exception("原题配图生成失败 mistake=%s", mistake_id)
            written = mistakes_store.write_explanation(mistake_id, revision, exp)
            if not written:
                logger.warning("讲解写入过期 mistake=%s revision=%s", mistake_id, revision)
        except Exception:  # noqa: BLE001
            logger.exception("讲解生成失败 mistake=%s", mistake_id)
            mistakes_store.fail_explanation(mistake_id, revision)


def _kp_retry_worker() -> None:
    """兜底重试：保存错题时 AI 归纳失败而落入“未分类/人工兜底”的记录。"""
    while not _stop.is_set():
        if _stop.wait(20.0):
            return
        try:
            rows = store.get_conn().execute(
                "SELECT id FROM mistakes WHERE kp_pending = 1 ORDER BY id LIMIT 10",
            ).fetchall()
            for row in rows:
                mistake = mistakes_store.raw_mistake(int(row[0]))
                if not mistake:
                    continue
                kp, ok = knowledge.normalize_knowledge_point(
                    mistake.get("stem") or "",
                    correct_answer=mistake.get("correct_answer"),
                    options=mistake.get("options"),
                )
                if not ok:
                    continue
                old_kp_id = int(mistake["knowledge_point_id"])
                new_kp_id = int(kp["id"])
                mistakes_store.set_knowledge_point_and_clear_pending(int(mistake["id"]), new_kp_id)
                if new_kp_id != old_kp_id:
                    knowledge_store.reset_due_for_new_mistake(new_kp_id)
        except Exception:  # noqa: BLE001
            logger.exception("知识点后台重试失败")
