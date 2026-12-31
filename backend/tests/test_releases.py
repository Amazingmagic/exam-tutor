from __future__ import annotations

from app.routers import releases as releases_router


def test_apk_range_downloads_are_not_rate_limited(client, monkeypatch):
    releases_router.RELEASES_DIR.mkdir(parents=True, exist_ok=True)
    apk = releases_router.RELEASES_DIR / "v9.9.9.apk"
    apk.write_bytes(b"x" * 4096)
    monkeypatch.setattr(releases_router, "get_releases", lambda: [{
        "tag": "v9.9.9",
        "apk_url": "https://example.invalid/ExamTutor.apk",
    }])
    try:
        for _ in range(25):
            response = client.get(
                "/api/releases/v9.9.9/apk",
                headers={"Range": "bytes=0-99"},
            )
            assert response.status_code in (200, 206), response.text
    finally:
        apk.unlink(missing_ok=True)
