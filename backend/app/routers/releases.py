"""App 安装包版本与私有下载接口。

- 版本清单来自服务器本地 data/releases/releases.json，不再从公开 GitHub Release 读取。
- APK 文件存放在 data/releases/<tag>.apk。
- 版本列表需要登录；下载需要登录态或带短时签名 token（供系统浏览器下载）。
"""
from __future__ import annotations

import json
import re
import threading
import time
import weakref
from urllib.parse import quote

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse

from .. import auth, security, store
from ..config import DATA_DIR, settings

router = APIRouter(prefix="/api/releases", tags=["releases"])

RELEASES_DIR = DATA_DIR / "releases"
APK_TOKEN_TTL = 6 * 3600  # 下载 token 有效期 6 小时
_TAG_RE = re.compile(r"^[A-Za-z0-9._-]{1,50}$")

# 按 tag 串行化 APK 读取/分发，防止极端并发下同时写文件
_apk_locks = weakref.WeakValueDictionary()
_apk_locks_guard = threading.Lock()


def _apk_lock(tag: str) -> threading.Lock:
    with _apk_locks_guard:
        return _apk_locks.setdefault(tag, threading.Lock())


def _manifest_path():
    return RELEASES_DIR / "releases.json"


def get_releases() -> list[dict]:
    """读取服务器本地发布清单；APK 文件不存在时不暴露下载入口。"""
    path = _manifest_path()
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    if not isinstance(raw, list):
        return []
    out: list[dict] = []
    for item in raw:
        if not isinstance(item, dict) or item.get("draft"):
            continue
        tag = str(item.get("tag") or "").strip()
        if not tag or not _TAG_RE.match(tag):
            continue
        apk_path = RELEASES_DIR / f"{tag}.apk"
        apk_exists = apk_path.is_file()
        out.append({
            "tag": tag,
            "name": str(item.get("name") or tag),
            "body": str(item.get("body") or ""),
            "published_at": item.get("published_at"),
            "prerelease": bool(item.get("prerelease", False)),
            "apk_size": apk_path.stat().st_size if apk_exists else None,
            "apk_file": apk_path.name if apk_exists else None,
        })
    return out


def _make_download_token(tag: str) -> str:
    now = int(time.time())
    return jwt.encode(
        {"scope": "apk", "tag": tag, "iat": now, "exp": now + APK_TOKEN_TTL},
        settings.jwt_secret,
        algorithm="HS256",
    )


def _valid_download_token(tag: str, token: str | None) -> bool:
    if not token:
        return False
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return False
    return payload.get("scope") == "apk" and payload.get("tag") == tag


def _has_valid_session_cookie(request: Request) -> bool:
    cookie = request.cookies.get(auth.COOKIE_NAME)
    if not cookie:
        return False
    payload = auth.decode_token(cookie)
    if not payload or not payload.get("sub"):
        return False
    try:
        user = store.get_user(int(payload["sub"]))
    except (TypeError, ValueError):
        return False
    if not user:
        return False
    return int(payload.get("sv", 0)) == int(user.get("session_version") or 0)


@router.get("")
def list_releases(request: Request, user: dict = Depends(auth.get_current_user)):
    security.hit(f"releases:{security.client_ip(request)}", 30, 60)
    releases = []
    for release in get_releases():
        item = {
            key: value for key, value in release.items()
            if key not in ("apk_file", "apk_url")
        }
        if release.get("apk_size") is not None:
            token = _make_download_token(release["tag"])
            item["download_url"] = (
                f"/api/releases/{quote(release['tag'], safe='')}/apk?token={quote(token)}"
            )
        releases.append(item)
    return {"releases": releases}


@router.get("/{tag}/apk")
def download_apk(
    tag: str,
    request: Request,
    token: str | None = Query(default=None),
):
    ip = security.client_ip(request)
    if request.headers.get("range"):
        # Android/浏览器下载会用大量 Range 分段请求续传，逐段计数会误伤正常下载
        security.hit(f"apk-range:{ip}", 600, 600, "下载过于频繁，请稍后再试")
    else:
        security.hit(f"apk:{ip}", 20, 600, "下载过于频繁，请稍后再试")
    if not _TAG_RE.match(tag):
        raise HTTPException(404, "版本不存在")
    if not _valid_download_token(tag, token) and not _has_valid_session_cookie(request):
        raise HTTPException(401, "下载凭证无效或已过期，请登录后重新打开页面")
    rel = next((r for r in get_releases() if r["tag"] == tag), None)
    if not rel or not rel.get("apk_file"):
        raise HTTPException(404, "该版本没有安装包")

    cached = RELEASES_DIR / str(rel["apk_file"])
    with _apk_lock(tag):
        if not cached.is_file():
            raise HTTPException(404, "该版本没有安装包")
    filename = f"AI错题训练-{tag}.apk"
    return FileResponse(
        cached,
        media_type="application/vnd.android.package-archive",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )
