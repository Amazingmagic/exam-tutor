"""孩子档案：唯一孩子档案的增删改查 + 学生登录账号的创建/重置/注销。

家庭内所有家长/管理员共享同一份学生、试卷、批改与错题数据；
学生账号（users.role='student'）绑定自己的学生档案，只能看到自己的记录。
"""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request

from .. import auth, security, store
from ..db import transaction
from ..models import StudentAccountPasswordRequest, StudentAccountRequest, StudentRequest

router = APIRouter(prefix="/api/students", tags=["students"])

MAX_STUDENTS = 1


@router.get("")
def list_students(user: dict = Depends(auth.get_current_user)):
    # 学生账号只看自己的档案
    students = store.list_students()
    if user["role"] == "student":
        students = [item for item in students if item["id"] == user.get("student_id")]
    return {"students": students}


@router.post("")
def create_student(req: StudentRequest, user: dict = Depends(auth.require_teacher)):
    name = req.name.strip()
    if not name:
        raise HTTPException(400, "学生姓名不能为空")
    grade = req.grade.strip() or None if req.grade else None
    try:
        with transaction():
            students = store.list_students()
            if len(students) >= MAX_STUDENTS:
                raise HTTPException(409, "只能创建一个孩子档案")
            if any(s["name"].casefold() == name.casefold() for s in students):
                raise HTTPException(409, "已存在孩子档案")
            return store.create_student(user["id"], name, grade)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "已存在孩子档案") from None


@router.patch("/{student_id}")
def rename_student(req: StudentRequest, student: dict = Depends(auth.get_owned_student),
                   user: dict = Depends(auth.require_teacher)):
    name = req.name.strip()
    if not name:
        raise HTTPException(400, "学生姓名不能为空")
    grade = req.grade.strip() or None if req.grade else None
    try:
        store.rename_student(student["id"], name, grade, "grade" in req.model_fields_set)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "已存在孩子档案") from None
    return store.get_student(student["id"])


@router.delete("/{student_id}")
def delete_student(student: dict = Depends(auth.get_owned_student),
                   user: dict = Depends(auth.require_teacher)):
    if student["is_self"]:
        raise HTTPException(400, "不能删除“我自己”")
    try:
        store.delete_student(student["id"])
    except sqlite3.IntegrityError:
        raise HTTPException(409, "该学生名下还有错题，请先处理错题") from None
    return {"ok": True}


# ---------------------------------------------------------------------------
# 学生登录账号
# ---------------------------------------------------------------------------

@router.post("/{student_id}/account", status_code=201)
def create_account(req: StudentAccountRequest, request: Request,
                   student: dict = Depends(auth.get_owned_student),
                   user: dict = Depends(auth.require_teacher)):
    """给学生档案开通登录账号。学生登录后可自助上传作答、查看批改与讲解。"""
    security.hit(f"mkacct:{user['id']}", 20, 3600, "创建过于频繁，请稍后再试")
    username = req.username.strip()
    if store.get_account_for_student(student["id"]):
        raise HTTPException(409, "该学生已有账号，可重置密码或先注销")
    if store.get_user_by_username(username):
        raise HTTPException(409, "用户名已被占用")
    try:
        uid = store.create_student_account(
            user["id"], student["id"], username, auth.hash_password(req.password),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "用户名已被占用或该学生已有账号") from None
    return {"id": uid, "username": username}


@router.post("/{student_id}/account/password")
def reset_account_password(req: StudentAccountPasswordRequest,
                           student: dict = Depends(auth.get_owned_student),
                           user: dict = Depends(auth.require_teacher)):
    """老师重置学生账号密码（学生忘记密码时）。"""
    acct = store.get_account_for_student(student["id"])
    if not acct:
        raise HTTPException(404, "该学生还没有登录账号")
    store.set_password(acct["id"], auth.hash_password(req.password))
    return {"ok": True}


@router.delete("/{student_id}/account")
def delete_account(student: dict = Depends(auth.get_owned_student),
                   user: dict = Depends(auth.require_teacher)):
    """注销学生登录账号（批改数据保留，学生无法再登录）。"""
    if not store.delete_student_account(student["id"]):
        raise HTTPException(404, "该学生还没有登录账号")
    return {"ok": True}
