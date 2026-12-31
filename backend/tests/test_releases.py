from __future__ import annotations

import json
from app.routers import releases as releases_router


def test_private_apk_release_requires_login_and_signed_token(client):
    releases_router.RELEASES_DIR.mkdir(parents=True, exist_ok=True)
    apk = releases_router.RELEASES_DIR / "v9.9.9.apk"
    manifest = releases_router.RELEASES_DIR / "releases.json"
    apk.write_bytes(b"x" * 4096)
    manifest.write_text(json.dumps([{
        "tag": "v9.9.9",
        "name": "AI错题训练 v9.9.9",
        "body": "test release",
        "published_at": "2026-12-31T00:00:00Z",
        "prerelease": False,
    }], ensure_ascii=False), encoding="utf-8")
    try:
        assert client.get("/api/releases").status_code == 401
        assert client.get("/api/releases/v9.9.9/apk").status_code == 401

        registered = client.post("/api/auth/register", json={
            "username": "release-admin", "password": "release-password-123",
        })
        assert registered.status_code == 200, registered.text
        listed = client.get("/api/releases")
        assert listed.status_code == 200, listed.text
        releases = listed.json()["releases"]
        assert releases[0]["tag"] == "v9.9.9"
        assert releases[0]["apk_size"] == 4096
        download_url = releases[0]["download_url"]
        assert download_url.startswith("/api/releases/v9.9.9/apk?token=")

        # 模拟外部系统浏览器：没有会话 cookie，仅凭短时 token 下载
        client.cookies.clear()
        assert client.get("/api/releases/v9.9.9/apk").status_code == 401
        assert client.get("/api/releases/v9.9.9/apk?token=bad").status_code == 401
        for _ in range(25):
            response = client.get(download_url, headers={"Range": "bytes=0-99"})
            assert response.status_code in (200, 206), response.text
    finally:
        apk.unlink(missing_ok=True)
        manifest.unlink(missing_ok=True)
