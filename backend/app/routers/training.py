"""今日错题强化与综合错题突击训练接口。"""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Query

from .. import auth, training
from ..db import get_conn
from ..models import TrainingAnswersRequest
from ..store import knowledge as knowledge_store
from ..store import training as training_store

router = APIRouter(prefix="/api/training", tags=["training"])
overview_router = APIRouter(prefix="/api", tags=["overview"])


def _raise(exc: training.TrainingError):
    raise HTTPException(exc.status_code, exc.message)


@router.get("/daily")
def get_daily(user: dict = Depends(auth.get_current_user)):
    day = training_store.today_key()
    session = training_store.get_daily_session(day)
    kps = knowledge_store.select_daily_knowledge_points(training.DAILY_KP_LIMIT)
    return {
        "date": day,
        "session": training.public_session(session) if session else None,
        "can_start": bool(kps),
        "knowledge_point_count": len(kps),
    }


@router.post("/daily/start")
def start_daily(user: dict = Depends(auth.get_current_user)):
    try:
        session = training.start_daily(user)
    except training.TrainingError as exc:
        _raise(exc)
    return {"session": training.public_session(session)}


@router.put("/daily/answers")
def save_daily_answers(
    req: TrainingAnswersRequest, user: dict = Depends(auth.get_current_user),
):
    session = training_store.get_daily_session(training_store.today_key())
    if not session:
        raise HTTPException(404, "今日强化尚未开始")
    try:
        updated = training.save_answers(session["id"], req.answers)
    except training.TrainingError as exc:
        _raise(exc)
    return {"session": training.public_session(updated)}


@router.post("/daily/submit")
def submit_daily(
    req: TrainingAnswersRequest, user: dict = Depends(auth.get_current_user),
):
    session = training_store.get_daily_session(training_store.today_key())
    if not session:
        raise HTTPException(404, "今日强化尚未开始")
    answers = {**(session.get("answers") or {}), **(req.answers or {})}
    try:
        updated = training.submit_session(session["id"], answers, user)
    except training.TrainingError as exc:
        _raise(exc)
    return {"session": training.public_session(updated)}


@router.post("/daily/regenerate")
def regenerate_daily(user: dict = Depends(auth.require_admin)):
    try:
        session = training.start_daily(user, regenerate=True)
    except training.TrainingError as exc:
        _raise(exc)
    return {"session": training.public_session(session)}


@router.get("/comprehensive")
def get_comprehensive(user: dict = Depends(auth.get_current_user)):
    session = training_store.get_comprehensive_session()
    kps = knowledge_store.select_all_pending_knowledge_points()
    return {
        "session": training.public_session(session) if session else None,
        "can_start": bool(kps),
        "knowledge_point_count": len(kps),
    }


@router.post("/comprehensive/start")
def start_comprehensive(user: dict = Depends(auth.get_current_user)):
    try:
        session = training.start_comprehensive(user)
    except training.TrainingError as exc:
        _raise(exc)
    return {"session": training.public_session(session)}


@router.put("/comprehensive/answers")
def save_comprehensive_answers(
    req: TrainingAnswersRequest, user: dict = Depends(auth.get_current_user),
):
    session = training_store.get_comprehensive_session()
    if not session:
        raise HTTPException(404, "综合突击尚未开始")
    try:
        updated = training.save_answers(session["id"], req.answers)
    except training.TrainingError as exc:
        _raise(exc)
    return {"session": training.public_session(updated)}


@router.post("/comprehensive/submit")
def submit_comprehensive(
    req: TrainingAnswersRequest, user: dict = Depends(auth.get_current_user),
):
    session = training_store.get_comprehensive_session()
    if not session:
        raise HTTPException(404, "综合突击尚未开始")
    answers = {**(session.get("answers") or {}), **(req.answers or {})}
    try:
        updated = training.submit_session(session["id"], answers, user)
    except training.TrainingError as exc:
        _raise(exc)
    return {"session": training.public_session(updated)}


@overview_router.get("/overview")
def overview(user: dict = Depends(auth.get_current_user)):
    conn = get_conn()
    where = ""
    params: list = []
    if user["role"] == "student":
        where = " AND m.student_id = ?"
        params.append(user.get("student_id"))
    row = conn.execute(
        f"""SELECT COUNT(*) AS total,
                   COALESCE(SUM(CASE WHEN m.review_status != 'mastered' THEN 1 ELSE 0 END), 0) AS pending,
                   COUNT(DISTINCT CASE WHEN m.review_status != 'mastered'
                         THEN m.knowledge_point_id END) AS pending_knowledge_points
            FROM mistakes m WHERE 1 = 1{where}""",
        params,
    ).fetchone()
    now = time.time()
    kp_where = " AND m.student_id = ?" if user["role"] == "student" else ""
    due = conn.execute(
        f"""SELECT COUNT(DISTINCT m.knowledge_point_id)
            FROM mistakes m JOIN knowledge_points kp ON kp.id = m.knowledge_point_id
            WHERE m.review_status != 'mastered' AND kp.due_at <= ?{kp_where}""",
        [now, *params],
    ).fetchone()[0]
    return {
        "total_mistakes": int(row["total"] or 0),
        "pending_mistakes": int(row["pending"] or 0),
        "pending_knowledge_points": int(row["pending_knowledge_points"] or 0),
        "due_knowledge_points": int(due or 0),
    }
