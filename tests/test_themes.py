"""Theme tokens: completeness, readability and "no hard-coded colours".

These are static checks (no browser needed). They guard the two bugs that made
themes look half-applied: literal colours left in the stylesheets, and tokens
that only some themes defined.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CSS_DIR = ROOT / "static" / "css"
THEMES_JS = ROOT / "static" / "js" / "themes.js"

TOKENS = [
    "--bg-base", "--bg-surface", "--bg-overlay",
    "--text-primary", "--text-secondary", "--text-muted",
    "--accent", "--accent-hover", "--border",
    "--success", "--warning", "--error",
]

HEX = re.compile(r"^#[0-9a-f]{6}$")


# ─── helpers ─────────────────────────────────────────────────────────────────

def _block(text: str, start: int) -> str:
    """Return the balanced {...} block that starts at/after `start`."""
    begin = text.index("{", start)
    depth = 0
    for i in range(begin, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[begin:i + 1]
    raise AssertionError("unbalanced braces")


def load_themes() -> dict:
    """Parse `Themes.list` out of themes.js (plain object literal, no JS engine)."""
    src = THEMES_JS.read_text(encoding="utf-8")
    list_body = _block(src, src.index("list:"))
    themes = {}
    for match in re.finditer(r"'([a-z0-9-]+)':\s*\{", list_body):
        body = _block(list_body, match.start())
        colors = dict(re.findall(r"'(--[a-z-]+)':\s*'(#[0-9a-fA-F]{6})'", body))
        type_match = re.search(r"type:\s*'(\w+)'", body)
        themes[match.group(1)] = {
            "type": type_match.group(1) if type_match else None,
            "colors": {k: v.lower() for k, v in colors.items()},
        }
    return themes


def luminance(hex_color: str) -> float:
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def css_files() -> list[Path]:
    return sorted(CSS_DIR.glob("*.css"))


def strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


@pytest.fixture(scope="module")
def themes() -> dict:
    return load_themes()


# ─── theme definitions ───────────────────────────────────────────────────────

def test_all_themes_are_parsed(themes):
    assert len(themes) == 15
    assert "catppuccin-mocha" in themes


@pytest.mark.parametrize("token", TOKENS)
def test_every_theme_defines_every_token(themes, token):
    missing = [name for name, t in themes.items() if token not in t["colors"]]
    assert not missing, f"{token} missing in: {', '.join(missing)}"


def test_token_values_are_six_digit_hex(themes):
    for name, theme in themes.items():
        for token, value in theme["colors"].items():
            assert HEX.match(value), f"{name}: {token} = {value!r}"


def test_theme_types_are_dark_or_light(themes):
    for name, theme in themes.items():
        assert theme["type"] in {"dark", "light"}, f"{name}: {theme['type']!r}"
    assert {t["type"] for t in themes.values()} == {"dark", "light"}


def test_themes_js_declares_the_same_token_list():
    """The TOKENS array drives what gets published; keep it in sync with the test."""
    src = THEMES_JS.read_text(encoding="utf-8")
    declared = re.search(r"TOKENS:\s*\[(.*?)\]", src, re.S).group(1)
    assert sorted(re.findall(r"'(--[a-z-]+)'", declared)) == sorted(TOKENS)


def test_body_text_is_readable(themes):
    """Primary text must clear WCAG AA; secondary/muted must stay legible.

    Muted text is deliberately subtle, but below ~2.75:1 it stops being
    readable at hint sizes (Nord's nord3 was 1.7:1 before it was fixed).
    """
    for name, c in ((n, t["colors"]) for n, t in themes.items()):
        base = c["--bg-base"]
        assert contrast(c["--text-primary"], base) >= 4.5, f"{name}: primary text"
        assert contrast(c["--text-secondary"], base) >= 3.0, f"{name}: secondary text"
        assert contrast(c["--text-muted"], base) >= 2.75, f"{name}: muted text"


def test_light_themes_have_dark_text_and_vice_versa(themes):
    for name, theme in themes.items():
        base, text = theme["colors"]["--bg-base"], theme["colors"]["--text-primary"]
        if theme["type"] == "light":
            assert luminance(text) < luminance(base), f"{name}: light theme with light text"
        else:
            assert luminance(text) > luminance(base), f"{name}: dark theme with dark text"


def test_surfaces_layer_from_base_to_overlay(themes):
    """surface/overlay must stay distinguishable from the base background."""
    for name, c in ((n, t["colors"]) for n, t in themes.items()):
        assert c["--bg-base"] != c["--bg-surface"] != c["--bg-overlay"], name


# ─── stylesheets ─────────────────────────────────────────────────────────────

def test_root_defaults_match_the_theme_fallbacks():
    """base.css ships the default theme; themes.js FALLBACKS must agree."""
    css = strip_comments((CSS_DIR / "base.css").read_text(encoding="utf-8"))
    root = _block(css, css.index(":root"))
    defaults = dict(re.findall(r"(--[a-z-]+):\s*(#[0-9a-f]{6})", root))
    src = THEMES_JS.read_text(encoding="utf-8")
    fallbacks = _block(src, src.index("FALLBACKS:"))
    js_defaults = {k: v.lower() for k, v in re.findall(r"'(--[a-z-]+)':\s*'(#[0-9a-fA-F]{6})'", fallbacks)}
    for token in TOKENS:
        assert js_defaults[token] == defaults[token], f"{token}: css {defaults[token]} vs js {js_defaults[token]}"


def test_every_colour_token_has_an_rgb_triplet():
    """Translucent variants are built as rgba(var(--token-rgb), a)."""
    css = strip_comments((CSS_DIR / "base.css").read_text(encoding="utf-8"))
    root = _block(css, css.index(":root"))
    all_css = "\n".join(strip_comments(p.read_text(encoding="utf-8")) for p in css_files())
    used_in_rgba = set(re.findall(r"rgba\(\s*var\((--[\w-]+)-rgb\)", all_css))
    required = used_in_rgba | {"--bg-base", "--bg-surface", "--text-primary", "--accent", "--border", "--danger"}

    for token in sorted(required):
        triplet = re.search(rf"{re.escape(token)}-rgb:\s*(\d+),\s*(\d+),\s*(\d+)", root)
        assert triplet, f"{token}-rgb missing in :root"
        hex_color = re.search(rf"{re.escape(token)}:\s*(#[0-9a-f]{{6}})", root).group(1)
        expected = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
        assert [int(g) for g in triplet.groups()] == expected, f"{token}-rgb does not match {token}"


def test_no_literal_colours_outside_the_root_block():
    """The bug: rgba(30, 30, 46, .97) kept the settings dialog dark on light themes.

    Only :root may hold literal colours. Everywhere else a colour must come
    from a token — except pure black/white, used for shadows, backdrops and
    glows, which are theme-independent by design.
    """
    offenders = []
    for path in css_files():
        css = strip_comments(path.read_text(encoding="utf-8"))
        if path.name == "base.css":
            # drop the :root declaration block (and its light override)
            css = re.sub(r":root[^{]*\{[^{}]*\}", "", css, flags=re.S)
        for line_no, line in enumerate(css.splitlines(), 1):
            for hex_color in re.findall(r"#[0-9a-fA-F]{3,8}\b", line):
                offenders.append(f"{path.name}:{line_no}: {hex_color}")
            for fn in re.findall(r"rgba?\(([^()]*)\)", line):
                channels = [c.strip() for c in fn.split(",")[:3]]
                if channels not in (["0", "0", "0"], ["255", "255", "255"]):
                    offenders.append(f"{path.name}:{line_no}: rgb({fn})")
    assert not offenders, "literal colours must come from tokens:\n  " + "\n  ".join(offenders)


def test_every_var_reference_is_defined():
    """Catches typos like `color: var(--text)` that silently break an element."""
    css = "\n".join(strip_comments(p.read_text(encoding="utf-8")) for p in css_files())
    defined = set(re.findall(r"(--[\w-]+)\s*:", css))
    defined |= {f"{token}-rgb" for token in TOKENS}
    defined |= {"--on-accent", "--select-arrow", "--danger", "--danger-rgb"}
    used = set(re.findall(r"var\(\s*(--[\w-]+)", css))
    assert not (used - defined), f"undefined custom properties: {sorted(used - defined)}"


def test_translucent_surfaces_use_rgb_triplets():
    """Anything that used to be a hard-coded rgba() now reads a triplet."""
    css = "\n".join(strip_comments(p.read_text(encoding="utf-8")) for p in css_files())
    triplets = set(re.findall(r"rgba\(\s*var\((--[\w-]+-rgb)\)", css))
    assert {"--bg-surface-rgb", "--bg-base-rgb", "--accent-rgb"} <= triplets


# ─── toggle geometry ─────────────────────────────────────────────────────────

def _toggle_rules() -> list[dict]:
    """Sizes declared for .toggle-slider (desktop + the touch override)."""
    rules = []
    for path in (CSS_DIR / "controls.css", CSS_DIR / "responsive.css"):
        css = strip_comments(path.read_text(encoding="utf-8"))
        for body in re.findall(r"\.toggle-slider\s*\{([^{}]*)\}", css):
            rule = {}
            for name, value in re.findall(r"(--toggle-[\w-]+|width|height|border):\s*([^;]+)", body):
                rule[name] = value.strip()
            if "width" in rule and "height" in rule:
                rules.append(rule)
    return rules


def test_toggle_knob_is_centred_on_every_track_size():
    """The knob sat at a fixed top: 2px, so the 48×28 touch track pushed it up.

    The stylesheet centres it with `top: 50%` + a negative half-height margin
    and parks it with `left: calc(100% - knob - gap)`; this models both track
    sizes and checks the gaps come out symmetric.
    """
    controls = strip_comments((CSS_DIR / "controls.css").read_text(encoding="utf-8"))
    knob_rule = re.search(r"\.toggle-slider::after\s*\{([^{}]*)\}", controls).group(1)
    checked = re.search(r"input:checked\s*\+\s*\.toggle-slider::after\s*\{([^{}]*)\}", controls).group(1)
    assert re.search(r"top:\s*50%", knob_rule), "knob must be centred vertically with top: 50%"
    assert re.search(r"margin-top:\s*calc\(var\(--toggle-knob\)\s*/\s*-2\)", knob_rule)
    assert re.search(r"left:\s*calc\(100%\s*-\s*var\(--toggle-knob\)\s*-\s*var\(--toggle-gap\)\)", checked)

    rules = _toggle_rules()
    assert len(rules) >= 2, "expected a desktop and a touch track size"
    for rule in rules:
        knob = float(rule.get("--toggle-knob", "16px").removesuffix("px"))
        gap = float(rule.get("--toggle-gap", "2px").removesuffix("px"))
        border = 2 * float(rule.get("border", "1px").split()[0].removesuffix("px"))
        inner_w = float(rule["width"].removesuffix("px")) - border
        inner_h = float(rule["height"].removesuffix("px")) - border

        top = inner_h / 2 - knob / 2          # top: 50% + margin-top: -knob/2
        bottom = inner_h - top - knob
        assert top == bottom, f"{rule}: {top}px above vs {bottom}px below"
        assert top >= 0, f"{rule}: knob is taller than the track"

        # Unchecked: parked on the left with the declared gap; the rest is travel room
        off_left_gap = gap
        off_right_gap = inner_w - gap - knob
        assert off_right_gap > 0, f"{rule}: knob does not fit the track"

        # Checked: parked on the right with the very same gap on that side
        on_left_offset = inner_w - knob - gap
        on_right_gap = inner_w - on_left_offset - knob
        assert on_right_gap == off_left_gap == gap, f"{rule}: {on_right_gap}px right vs {off_left_gap}px left"
        assert on_left_offset == off_right_gap, f"{rule}: knob does not travel the full free width"
