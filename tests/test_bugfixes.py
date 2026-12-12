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
    assert "botyaranewtab-v7" in body
    assert "botyaranewtab-v6" not in body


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


# ─── 0.3.1: easter egg, bangs, engine switch ───────────────────────────────

def test_easter_egg_still_reports_the_nickname(client):
    payload = client.get("/api/search/parse", query_string={"q": "dimasbotyara"}).get_json()
    assert payload["type"] == "easter_egg"
    assert payload["navigate"] is True


def test_nickname_inside_a_phrase_is_still_the_egg(client):
    payload = client.get("/api/search/parse", query_string={"q": "hi dimasbotyara"}).get_json()
    assert payload["type"] == "easter_egg"


def test_bang_alias_resolves_to_the_canonical_service(client):
    aliased = client.get("/api/search/parse", query_string={"q": "!wiki cats"}).get_json()
    canonical = client.get("/api/search/parse", query_string={"q": "!w cats"}).get_json()
    assert aliased["url"] == canonical["url"]
    assert aliased["bang"] == "!w"
    assert aliased["bang_name"] == "Wikipedia"


def test_bare_bang_is_a_hint_not_a_search(client):
    """A naked "!w" used to fall through and search for the literal text."""
    payload = client.get("/api/search/parse", query_string={"q": "!w"}).get_json()
    assert payload["type"] == "bang_hint"
    assert payload["navigate"] is True


def test_bang_catalog_is_large_and_labelled(client):
    bangs = client.get("/api/search/bangs").get_json()
    assert isinstance(bangs, list) and len(bangs) >= 60
    for entry in bangs:
        assert entry["bang"].startswith("!")
        assert entry["name"] and entry["group"]
        assert entry["url"].count("{}") == 1
        assert isinstance(entry["aliases"], list)

    by_bang = {b["bang"]: b for b in bangs}
    # A spread of the services the user asked for
    for bang in ("!g", "!b", "!br", "!gh", "!sp", "!npm", "!pypi", "!mdn", "!so",
                 "!yt", "!spotify", "!twitch", "!imdb", "!kp", "!steam",
                 "!amazon", "!ozon", "!wb", "!avito", "!maps", "!osm", "!img",
                 "!weather", "!translate", "!deepl", "!habr", "!vk", "!hh"):
        assert bang in by_bang, bang


def test_bang_names_are_unique_enough_to_be_useful(client):
    bangs = client.get("/api/search/bangs").get_json()
    names = [b["name"] for b in bangs]
    assert len(names) == len(set(names))


def test_product_hunt_is_not_filed_under_dev(client):
    """!ph is Product Hunt — fun, but not exactly a developer tool."""
    bangs = {b["bang"]: b for b in client.get("/api/search/bangs").get_json()}
    assert bangs["!ph"]["name"] == "Product Hunt"
    assert bangs["!ph"]["group"] == "products"
    assert bangs["!ph"]["url"].startswith("https://www.producthunt.com/")


def test_every_bang_group_is_known(client):
    """A typo in `group` would silently create a one-item group."""
    known = {"web", "knowledge", "dev", "products", "media",
             "geo", "shop", "ru", "tools"}
    groups = {b["group"] for b in client.get("/api/search/bangs").get_json()}
    assert groups <= known, groups - known


def test_alias_does_not_shadow_a_real_bang(client):
    from search_engine import BANG_ALIASES, BANG_COMMANDS

    assert not (set(BANG_ALIASES) & set(BANG_COMMANDS))


def test_bangs_can_be_switched_off(client):
    """"Bang commands" off must make "!g cats" a plain search."""
    assert client.post("/api/settings", json={"search_bangs": False}).status_code == 200
    try:
        payload = client.get("/api/search/parse", query_string={"q": "!g cats"}).get_json()
        assert payload["type"] == "redirect"
        assert payload["url"].startswith("https://www.google.com/search")
        assert "cats" in payload["url"]
        assert "bang" not in payload
    finally:
        client.post("/api/settings", json={"search_bangs": True})


def test_bangs_are_on_by_default_for_the_parse_endpoint(client):
    payload = client.get("/api/search/parse", query_string={"q": "!gh flask"}).get_json()
    assert payload["bang"] == "!gh"
    assert "github.com" in payload["url"]


def test_search_parse_reports_navigate_for_urls_and_queries(client):
    url = client.get("/api/search/parse", query_string={"q": "example.com"}).get_json()
    query = client.get("/api/search/parse", query_string={"q": "cats"}).get_json()
    assert url["navigate"] is False
    assert query["navigate"] is True


# ─── front-end behaviour that is easy to regress silently ──────────────────

def test_search_js_keeps_the_text_after_the_easter_egg():
    """Second Enter has to have something to search for.

    The old handler called Search.clear() right after the confetti, so pressing
    Enter twice searched for nothing at all.
    """
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    src = (root / "static" / "js" / "search.js").read_text(encoding="utf-8")

    egg_block = src[src.index("result.type === 'easter_egg'"):]
    egg_block = egg_block[:egg_block.index("// ── Real navigation ──")]
    assert "this.clear()" not in egg_block, "the easter egg must not wipe the query"
    assert "eggSearched" in egg_block


def test_second_enter_searches_the_selected_engine():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    src = (root / "static" / "js" / "search.js").read_text(encoding="utf-8")

    # One client-side source of truth for the search URLs, keyed by engine
    assert "engineUrls" in src
    definition = src[src.index("fallbackSearchUrl(query) {"):]
    definition = definition[:definition.index("},")]
    assert "App.settings.search_engine" in definition
    assert "engineUrls[engine]" in definition


def test_engine_switch_has_no_toast():
    """The icon + placeholder already show the engine; a toast was just noise."""
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    src = (root / "static" / "js" / "search.js").read_text(encoding="utf-8")
    cycle = src[src.index("cycleEngine()"):]
    cycle = cycle[:cycle.index("async onInput()")]
    assert "Toast" not in cycle


def test_engine_icons_share_one_box():
    """Font icons and the letter "Y" used to differ by ~2px."""
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    css = (root / "static" / "css" / "search.css").read_text(encoding="utf-8")

    shared = css[css.index("#search-engine-icon {"):]
    shared = shared[:shared.index("}")]
    assert "width: 1.25rem" in shared
    assert "height: 1.25rem" in shared
    assert "font-size: 1.25rem" in shared

    # ...and neither variant may re-declare a different size
    for variant in (".search-engine-icon-text {", ".search-engine-icon-nf {"):
        block = css[css.index(variant):]
        block = block[:block.index("}")]
        assert "font-size" not in block, variant
