"""Regression tests for the bugs found in the 0.3.1 deep review."""

import io

import pytest

from utils import detect_font_format


# ─── Fonts ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("magic,expected", [
    (b"wOF2", "woff2"),
    (b"wOFF", "woff"),
    (b"OTTO", "otf"),
    (b"\x00\x01\x00\x00", "ttf"),
    (b"true", "ttf"),
    (b"ttcf", "ttf"),
    (b"<html>", None),
])
def test_detect_font_format_by_magic(magic, expected):
    assert detect_font_format(magic + b"\x00" * 100) == expected


def test_otf_font_is_installed_and_served(client):
    """`data[:5] == b'OTTO'` could never match: every .otf upload was rejected."""
    data = b"OTTO" + b"\x00" * 1500
    resp = client.post("/api/fonts/install", data={
        "file": (io.BytesIO(data), "Тестовый OTF.otf"),
    }, content_type="multipart/form-data")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["filename"] == "Тестовый OTF.otf"
    assert body["name"] == "Тестовый OTF"

    css = client.get("/api/fonts/custom.css").get_data(as_text=True)
    assert "font-family: 'Тестовый OTF'" in css
    assert "format('otf')" in css


def test_otf_magic_with_wrong_extension_is_still_rejected(client):
    resp = client.post("/api/fonts/install", data={
        "file": (io.BytesIO(b"OTTO" + b"\x00" * 1500), "font.png"),
    }, content_type="multipart/form-data")
    assert resp.status_code == 400


# ─── Countdowns ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("bad_date", [
    "2027-01-01garbage",
    "2027-01-01T99:99",
    "20270101",
    "2027-W01-1",
    "2027-02-30",
])
def test_countdown_requires_exact_iso_date(client, bad_date):
    """Only the first 10 chars used to be validated; the rest broke JS Date."""
    resp = client.post("/api/countdowns", json={"title": "x", "target_date": bad_date})
    assert resp.status_code == 400


# ─── Shortcut import ───────────────────────────────────────────────────────

def test_import_shortcuts_rejects_unsupported_extension(client):
    before = client.get("/api/shortcuts").get_json()
    resp = client.post("/api/shortcuts/import", data={
        "file": (io.BytesIO(b"https://example.com"), "bookmarks.txt"),
    }, content_type="multipart/form-data")
    assert resp.status_code == 400
    assert client.get("/api/shortcuts").get_json() == before


# ─── Background delete ─────────────────────────────────────────────────────

def test_deleting_selected_background_resets_source_and_removes_file(client):
    import os
    from PIL import Image
    from config import BACKGROUNDS_DIR

    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), "#cba6f7").save(buffer, "PNG")
    buffer.seek(0)
    bg = client.post("/api/backgrounds", data={
        "file": (buffer, "wall.png"),
    }, content_type="multipart/form-data").get_json()
    assert client.post("/api/settings", json={
        "bg_source": "image", "bg_image_id": bg["id"],
    }).status_code == 200

    assert client.delete(f"/api/backgrounds/{bg['id']}").status_code == 200
    settings = client.get("/api/settings").get_json()
    assert settings["bg_image_id"] is None
    assert settings["bg_source"] == "theme"
    assert not os.path.exists(os.path.join(BACKGROUNDS_DIR, bg["filename"]))


# ─── Weather provider symbol mapping ───────────────────────────────────────

@pytest.mark.parametrize("symbol", [
    "lightrainandthunder_day",
    "lightrainshowersandthunder_night",
    "lightsleetandthunder_day",
    "lightsnowandthunder_night",
    "lightssnowshowersandthunder_day",
    "lightssleetshowersandthunder_night",
])
def test_metno_light_thunder_symbols_map_to_thunderstorm(monkeypatch, symbol):
    import requests
    import weather

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "properties": {
                    "timeseries": [{
                        "data": {
                            "instant": {"details": {"air_temperature": 12.0}},
                            "next_1_hours": {"summary": {"symbol_code": symbol}},
                        }
                    }]
                }
            }

    def fake_get(url, timeout=5, **kwargs):
        if "api.open-meteo.com" in url:
            raise requests.ConnectTimeout()
        assert "api.met.no" in url
        return FakeResponse()

    weather._PREFERRED = None
    try:
        monkeypatch.setattr(weather.requests, "get", fake_get)
        data = weather.get_weather(55.42, 37.55)
        assert data["source"] == "met.no"
        assert data["weather_code"] == 95
        assert data["icon"] == "⛈️"
    finally:
        weather._PREFERRED = None


# ─── Front-end behaviour that is easy to regress silently ──────────────────

def _js(name):
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    return (root / "static" / "js" / name).read_text(encoding="utf-8")


def test_background_rotation_is_stopped_on_apply():
    """Disabling rotation (or switching away from images) must clear the timer."""
    src = _js("background.js")
    assert "this.removeRotate();" in src
    assert "function" not in src.split("removeRotate() {", 1)[1].split("}", 1)[0]
    reset = src[src.index("async apply(settings)"):]
    reset = reset[:reset.index("const source =")]
    assert "this.removeRotate();" in reset


def test_weather_cache_is_keyed_by_coordinates_and_units():
    src = _js("widgets.js")
    assert "weatherCacheKey(s)" in src
    assert "stored.key !== key" in src
    assert "localStorage.setItem('weather_cache', JSON.stringify({ key," in src


# ─── CSRF wildcard host must not leak into the Origin check ───────────────

def test_wildcard_allowed_hosts_does_not_disable_origin_check(client, monkeypatch):
    """BOTYARA_ALLOWED_HOSTS=* is documented to only skip the Host check;
    the Origin check (the real CSRF defence) must still reject foreign
    origins even when a reverse-proxy wildcard is configured."""
    import app as app_module

    monkeypatch.setattr(app_module, "_EXTRA_HOSTS", {"*"})

    resp = client.post(
        "/api/settings",
        json={"username": "hacked-via-wildcard"},
        headers={"Origin": "https://evil.example"},
        environ_overrides={"HTTP_HOST": "myhost.example"},
    )
    assert resp.status_code == 403
    assert client.get("/api/settings").get_json()["username"] != "hacked-via-wildcard"


def test_wildcard_allowed_hosts_still_skips_host_check(client, monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_EXTRA_HOSTS", {"*"})

    resp = client.post(
        "/api/settings",
        json={"sync_enabled": True},
        headers={"Origin": "http://myhost.example", "Sec-Fetch-Site": "same-origin"},
        environ_overrides={"HTTP_HOST": "myhost.example"},
    )
    assert resp.status_code == 200


def test_upload_handlers_check_the_response_status():
    for name, marker in (
        ("settings.js", "async handleBgUpload(e)"),
        ("settings.js", "'input-import-settings'"),
        ("settings.js", "'input-import-bookmarks'"),
        ("shortcuts.js", "async handleIconUpload(e)"),
        ("search.js", "async quickAdd()"),
    ):
        block = _js(name)
        block = block[block.index(marker):]
        block = block[:block.index("\n    },\n") if "\n    },\n" in block else len(block)]
        assert "resp.ok" in block, (name, marker)
