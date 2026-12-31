"""认证：bcrypt 密码哈希 + JWT 会话（httpOnly cookie）。

选 cookie 而非 Authorization 头：EventSource(SSE) 与 <img> 标签无法自定义
请求头，cookie 是它们唯一的鉴权通道；HttpOnly 同时免疫 XSS 窃取。
CSRF 由 SameSite=Lax + 写请求 Origin 校验（security.py）兜底。
"""
from __future__ import annotations

import time

import bcrypt
import jwt
from fastapi import Cookie, Depends, HTTPException, Response

from . import store
from .config import settings

COOKIE_NAME = "et_session"
TOKEN_TTL = 7 * 86400  # 7 天；剩余不足一半时自动续签


_PASSWORD_PREFIX = "bcrypt-sha256$"


def _prehash_password(password: str) -> bytes:
    import base64
    import hashlib

    digest = hashlib.sha256(password.encode("utf-8")).digest()
    return base64.b64encode(digest)


def hash_password(password: str) -> str:
    hashed = bcrypt.hashpw(_prehash_password(password), bcrypt.gensalt()).decode("ascii")
    return _PASSWORD_PREFIX + hashed


def verify_password(password: str, password_hash: str) -> bool:
    try:
        if password_hash.startswith(_PASSWORD_PREFIX):
            return bcrypt.checkpw(
                _prehash_password(password),
                password_hash[len(_PASSWORD_PREFIX):].encode("ascii"),
            )
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False


def create_token(user: dict) -> str:
    now = int(time.time())
    payload = {
        "sub": str(user["id"]),
        "username": user["username"],
        "role": user["role"],
        "sv": int(user.get("session_version") or 0),
        "iat": now,
        "exp": now + TOKEN_TTL,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return None


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE_NAME, token,
        max_age=TOKEN_TTL, httponly=True, samesite="lax",
        secure=settings.cookie_secure, path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


def get_current_user(
    response: Response,
    et_session: str | None = Cookie(default=None, alias=COOKIE_NAME),
) -> dict:
    if not et_session:
        raise HTTPException(401, "请先登录")
    payload = decode_token(et_session)
    if not payload:
        raise HTTPException(401, "登录已过期，请重新登录")
    user = store.get_user(int(payload["sub"]))
    if not user:
        raise HTTPException(401, "账号不存在")
    if int(payload.get("sv", 0)) != int(user.get("session_version") or 0):
        raise HTTPException(401, "密码已修改，请重新登录")
    if payload["exp"] - time.time() < TOKEN_TTL / 2:
        set_session_cookie(response, create_token(user))
    return user


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "需要管理员权限")
    return user


def require_teacher(user: dict = Depends(get_current_user)) -> dict:
    """家长/管理员通用能力（如应用题素材库维护）不对学生账号开放。"""
    if user["role"] == "student":
        raise HTTPException(403, "学生账号无此权限")
    return user


def filter_explanation_for_user(explanation: dict | None, user: dict) -> dict | None:
    """学生端只返回应用题题干，不返回答案与思路。"""
    if not explanation or user.get("role") != "student":
        return explanation
    result = dict(explanation)
    examples = result.get("examples")
    if isinstance(examples, str):
        examples = [examples]
    if isinstance(examples, list):
        hidden = []
        for item in examples:
            if isinstance(item, dict):
                hidden.append({"stem": str(item.get("stem") or "")})
            elif isinstance(item, str):
                hidden.append({"stem": item})
        result["examples"] = hidden
    return result


def filter_question_for_user(question: dict | None, user: dict) -> dict | None:
    if not question or user.get("role") != "student" or not question.get("explanation"):
        return question
    out = dict(question)
    out["explanation"] = filter_explanation_for_user(question["explanation"], user)
    return out


def get_owned_student(student_id: int, user: dict = Depends(get_current_user)) -> dict:
    student = store.get_student(student_id)
    if not student:
        raise HTTPException(404, "学生不存在")
    if user["role"] == "student" and student["id"] != user.get("student_id"):
        raise HTTPException(404, "学生不存在")
    return student




def filter_mistake_for_user(mistake: dict | None, user: dict) -> dict | None:
    if not mistake or user.get("role") != "student" or not mistake.get("explanation"):
        return mistake
    out = dict(mistake)
    out["explanation"] = filter_explanation_for_user(mistake["explanation"], user)
    return out


def get_owned_mistake(mistake_id: int, user: dict = Depends(get_current_user)) -> dict:
    mistake = store.get_mistake(mistake_id)
    if not mistake:
        raise HTTPException(404, "错题不存在")
    if user["role"] == "student" and mistake.get("student_id") != user.get("student_id"):
        raise HTTPException(404, "错题不存在")
    return mistake
