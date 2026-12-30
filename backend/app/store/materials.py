"""应用题素材库：分级词条背景卡的增删改查与按录入时间衰减的随机抽取。"""
from __future__ import annotations

import json
import random
import time

from ..config import settings
from ..db import get_conn, transaction

_LIST_FIELDS = {
    "characters": "characters_json",
    "locations": "locations_json",
    "activities": "activities_json",
    "props": "props_json",
}
_TEXT_FIELDS = {"theme", "category", "raw_examples"}


def _row_to_dict(row) -> dict:
    return {
        "id": row["id"],
        "theme": row["theme"],
        "category": row["category"],
        "characters": json.loads(row["characters_json"] or "[]"),
        "locations": json.loads(row["locations_json"] or "[]"),
        "activities": json.loads(row["activities_json"] or "[]"),
        "props": json.loads(row["props_json"] or "[]"),
        "raw_examples": row["raw_examples"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_materials() -> list[dict]:
    rows = get_conn().execute(
        "SELECT * FROM materials ORDER BY created_at DESC, id DESC"
    ).fetchall()
    return [_row_to_dict(row) for row in rows]


def get_material(material_id: int) -> dict | None:
    row = get_conn().execute(
        "SELECT * FROM materials WHERE id = ?", (material_id,)
    ).fetchone()
    return _row_to_dict(row) if row else None


def _list_json(items: list[str] | None) -> str:
    return json.dumps(list(items or []), ensure_ascii=False)


def create_material(theme: str, category: str, raw_examples: str,
                    characters: list[str] | None = None,
                    locations: list[str] | None = None,
                    activities: list[str] | None = None,
                    props: list[str] | None = None) -> dict:
    now = time.time()
    conn = get_conn()
    with transaction():
        cur = conn.execute(
            """INSERT INTO materials
               (theme, category, characters_json, locations_json, activities_json,
                props_json, raw_examples, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (theme, category, _list_json(characters), _list_json(locations),
             _list_json(activities), _list_json(props), raw_examples, now, now),
        )
    return get_material(cur.lastrowid)  # type: ignore[return-value]


def update_material(material_id: int, **fields) -> dict | None:
    updates: dict[str, object] = {}
    for key, value in fields.items():
        if key in _TEXT_FIELDS:
            updates[key] = value
        elif key in _LIST_FIELDS:
            updates[_LIST_FIELDS[key]] = _list_json(value)
        else:
            raise ValueError(f"未知素材字段: {key}")
    if not updates:
        return get_material(material_id)
    updates["updated_at"] = time.time()
    keys = list(updates)
    conn = get_conn()
    with transaction():
        cur = conn.execute(
            f"UPDATE materials SET {', '.join(k + ' = ?' for k in keys)} WHERE id = ?",
            [updates[k] for k in keys] + [material_id],
        )
    return get_material(material_id) if cur.rowcount else None


def delete_material(material_id: int) -> bool:
    conn = get_conn()
    with transaction():
        cur = conn.execute("DELETE FROM materials WHERE id = ?", (material_id,))
    return cur.rowcount > 0


def material_weight(material: dict, now: float | None = None) -> float:
    """权重 = 跨月常数递减的基础权重（有下限）× 月内半衰期指数衰减。"""
    created_at = float(material.get("created_at") or 0)
    now = time.time() if now is None else now
    age_days = max(0.0, (now - created_at) / 86400)
    month_days = max(1, settings.material_month_days)
    months = int(age_days // month_days)
    within_days = age_days - months * month_days
    base = max(settings.material_min_weight, 1.0 - settings.material_monthly_decay * months)
    half_life = max(0.001, settings.material_half_life_days)
    return base * (0.5 ** (within_days / half_life))


def _weighted_choice(items: list, weights: list[float], rng):
    total = sum(weight for weight in weights if weight > 0)
    if total <= 0:
        return rng.choice(items) if items else None
    target = rng.random() * total
    cumulative = 0.0
    for item, weight in zip(items, weights):
        cumulative += max(0.0, weight)
        if target < cumulative:
            return item
    return items[-1]


def pick_material(materials: list[dict] | None = None, *,
                  exclude_ids: set[int] | None = None,
                  now: float | None = None, rng=None) -> dict | None:
    """先按题材权重（题材内素材权重之和）选题材，再在题材内按素材权重选一条。"""
    pool = list_materials() if materials is None else list(materials)
    excluded = set(exclude_ids or ())
    candidates = [item for item in pool if item.get("id") not in excluded]
    if not candidates:
        candidates = pool
    if not candidates:
        return None
    rng = rng or random
    now = time.time() if now is None else now

    groups: dict[str, list[tuple[dict, float]]] = {}
    for material in candidates:
        theme = str(material.get("theme") or "").strip()
        groups.setdefault(theme, []).append((material, material_weight(material, now)))

    themes = list(groups)
    theme_weights = [sum(weight for _, weight in groups[theme]) for theme in themes]
    theme = _weighted_choice(themes, theme_weights, rng)
    entries = groups[theme]
    return _weighted_choice(
        [material for material, _ in entries],
        [weight for _, weight in entries],
        rng,
    )
