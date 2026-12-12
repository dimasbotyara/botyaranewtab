"""Regression tests for the bugs found in the 0.2.2 review.

Each test names the user-visible symptom it locks down.
"""

import io
import json

import pytest
from PIL import Image


def _png_bytes() -> io.BytesIO:
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), "#cba6f7").save(buffer, "PNG")
    buffer.seek(0)
    return buffer


# ─── search parsing ─────────────────────────────────────────────────────────

def test_repo_url_is_not_the_easter_egg(client):
    """github.com/dimasbotyara/botyaranewtab must open the repo."""
    result = client.get(
        "/api/search/parse", query_string={"q": "github.com/dimasbotyara/botyaranewtab"}
    ).get_json()
    assert result["type"] == "redirect"
    assert result["url"] == "https://github.com/dimasbotyara/botyaranewtab"
    assert result["navigate"] is False


def test_easter_egg_still_works_for_the_bare_word(client):
    assert client.get("/api/search/parse", query_string={"q": "dimasbotyara"}).get_json()["type"] == "easter_egg"


def test_conversion_is_detected_before_the_calculator(client):
    """"5 m to ft" used to fall through to the calculator only by luck."""
    result = client.get("/api/search/parse", query_string={"q": "5 m to ft"}).get_json()
    assert result["type"] == "conversion"
    assert result["result"] == "16.4042"
    assert result["search_url"].startswith("https://www.google.com/search")


def test_conversion_endpoint_supports_russian(client):
    result = client.get("/api/search/parse", query_string={"q": "5 км в мили"}).get_json()
    assert result["type"] == "conversion"
    assert result["to_unit"] == "mi"


def test_preview_and_enter_use_the_same_parser(client):
    """Colour and calculator previews must keep working next to conversions."""
    colour = client.get("/api/search/parse", query_string={"q": "#ff0000"}).get_json()
    assert colour["type"] == "color"

    calc = client.get("/api/search/parse", query_string={"q": "2+2"}).get_json()
    assert calc["type"] == "calculator"

    conversion = client.get("/api/search/parse", query_string={"q": "100 gb to mb"}).get_json()
    assert conversion["type"] == "conversion"
    assert conversion["result"] == "102400"

    plain = client.get("/api/search/parse", query_string={"q": "hello world"}).get_json()
    assert plain["type"] == "redirect"


def test_search_parse_never_returns_none_json(client):
    for query in ("", "5 km to miles", "2+2", "#ff0000", "example.com", "!g cats"):
        payload = client.get("/api/search/parse", query_string={"q": query}).get_json()
        assert isinstance(payload, dict)
        assert "navigate" in payload


# ─── shortcuts ──────────────────────────────────────────────────────────────

def test_empty_title_on_create_uses_the_host(client, monkeypatch):
    monkeypatch.setattr("app.get_favicon", lambda url: None)
    created = client.post("/api/shortcuts", json={"url": "https://www.example.com/x", "title": ""}).get_json()
    assert created["title"] == "example.com"
    client.delete(f"/api/shortcuts/{created['id']}")


def test_clearing_a_title_does_not_500(client, monkeypatch):
    """title=... or clean_url('') used to raise ValueError → 500."""
    monkeypatch.setattr("app.get_favicon", lambda url: None)
    sid = client.post("/api/shortcuts", json={"url": "https://example.com"}).get_json()["id"]

    resp = client.put(f"/api/shortcuts/{sid}", json={"title": ""})
    assert resp.status_code == 200
    assert resp.get_json()["title"] == "example.com"
    client.delete(f"/api/shortcuts/{sid}")


def test_cyrillic_icon_name_keeps_its_extension(client):
    """secure_filename('иконка.png') == 'png' — the icon had no extension."""
    resp = client.post("/api/shortcuts/icon", data={
        "file": (_png_bytes(), "иконка.png"),
    }, content_type="multipart/form-data")
    assert resp.status_code == 200
    path = resp.get_json()["path"]
    assert path.endswith(".png")

    assert client.get(f"/static/{path}").status_code == 200


# ─── fonts ──────────────────────────────────────────────────────────────────

def test_cyrillic_font_name_is_installed_and_served(client):
    data = b"wOF2" + b"\x00" * 1500
    resp = client.post("/api/fonts/install", data={
        "file": (io.BytesIO(data), "Мой Шрифт.woff2"),
    }, content_type="multipart/form-data")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["filename"] == "Мой Шрифт.woff2"

    css = client.get("/api/fonts/custom.css").get_data(as_text=True)
    assert "Мой Шрифт" in css


def test_wrong_extension_is_still_rejected(client):
    data = b"wOF2" + b"\x00" * 1500
    resp = client.post("/api/fonts/install", data={
        "file": (io.BytesIO(data), "font.png"),
    }, content_type="multipart/form-data")
    assert resp.status_code == 400


# ─── countdowns & weather validation ────────────────────────────────────────

@pytest.mark.parametrize("bad_date", ["not-a-date", "2026-13-45", "31.12.2026", ""])
def test_countdown_rejects_unparseable_dates(client, bad_date):
    resp = client.post("/api/countdowns", json={"title": "x", "target_date": bad_date})
    assert resp.status_code == 400


def test_countdown_accepts_iso_date(client):
    resp = client.post("/api/countdowns", json={"title": "Новый год", "target_date": "2027-01-01"})
    assert resp.status_code == 200
    client.delete(f"/api/countdowns/{resp.get_json()['id']}")


@pytest.mark.parametrize("query", [
    "lat=-100&lon=0",
    "lat=0&lon=200",
])
def test_out_of_range_coordinates_are_a_client_error(client, query):
    # Used to say 502 "providers unavailable" for a plainly invalid request
    assert client.get(f"/api/weather?{query}").status_code == 400
    assert client.get(f"/api/weather/reverse?{query}").status_code == 400


def test_notes_row_is_recreated_if_missing(client):
    """The IPC row could be deleted; a plain UPDATE then silently matched 0 rows."""
    from database import get_db

    conn = get_db()
    conn.execute("DELETE FROM notes WHERE id = 1")
    conn.commit()
    conn.close()

    assert client.post("/api/notes", json={"content": "снова тут"}).status_code == 200
    assert client.get("/api/notes").get_json()["content"] == "снова тут"


# ─── i18n ───────────────────────────────────────────────────────────────────

def test_translation_dictionaries_have_the_same_keys(client):
    from translations import TRANSLATIONS

    en = set(TRANSLATIONS["en"])
    ru = set(TRANSLATIONS["ru"])
    assert en == ru, f"en-only: {sorted(en - ru)}\nru-only: {sorted(ru - en)}"


def test_converter_categories_are_translated(client):
    from translations import TRANSLATIONS

    for lang in TRANSLATIONS:
        for category in ("length", "mass", "temperature", "data"):
            assert f"unit_{category}" in TRANSLATIONS[lang]
        assert "search_unit_converter_help" in TRANSLATIONS[lang]


def test_every_i18n_key_used_in_the_ui_exists():
    """A missing key used to render the raw key name in the interface."""
    import re
    from pathlib import Path

    from translations import TRANSLATIONS

    root = Path(__file__).resolve().parent.parent
    used = set()
    for path in list((root / "static" / "js").glob("*.js")) + [root / "templates" / "index.html"]:
        text = path.read_text(encoding="utf-8")
        # I18n.t('key') and I18n.t('key', 'fallback')
        used |= set(re.findall(r"I18n\.t\(\s*'([\w]+)'", text))
        used |= set(re.findall(r'data-i18n(?:-placeholder|-title)?="([\w]+)"', text))

    missing = used - set(TRANSLATIONS["en"])
    assert not missing, f"untranslated keys: {sorted(missing)}"


# ─── service worker ─────────────────────────────────────────────────────────

def test_service_worker_cache_was_bumped_for_this_release(client):
    """Assets are served stale-while-revalidate: a new tag is what ships them."""
    body = client.get("/sw.js").get_data(as_text=True)
    assert "botyaranewtab-v6" in body
    assert "botyaranewtab-v5" not in body


def test_service_worker_navigations_are_network_first(client):
    body = client.get("/sw.js").get_data(as_text=True)
    assert "request.mode === 'navigate'" in body


# ─── settings export/import round trip ──────────────────────────────────────

def test_settings_export_is_importable(client):
    client.post("/api/settings", json={"username": "Экспорт"})
    exported = json.loads(client.get("/api/settings/export").data)

    client.post("/api/settings", json={"username": "другое"})
    assert client.post("/api/settings/import", json=exported).status_code == 200
    assert client.get("/api/settings").get_json()["username"] == "Экспорт"
