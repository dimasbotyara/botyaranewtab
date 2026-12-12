"""Search engine logic: bang commands, URL detection, calculator, units, colors."""

import ast
import ipaddress
import math
import operator
import re
from urllib.parse import quote_plus, urlparse

from unit_converter import convert_units

SEARCH_ENGINES = {
    "google": "https://www.google.com/search?q={}",
    "yandex": "https://yandex.ru/search/?text={}",
    "duckduckgo": "https://duckduckgo.com/?q={}",
}

# ─── Bang commands ──────────────────────────────────────
# One tuple per service: (bang, url template, display name, group, aliases).
# `{}` is the percent-encoded query. Adding a service is one line, and every
# alias works exactly like the canonical bang.
BANG_TABLE = (
    # Web search
    ("!g", "https://www.google.com/search?q={}", "Google", "web", ("!google",)),
    ("!y", "https://yandex.ru/search/?text={}", "Yandex", "web", ("!ya", "!yandex")),
    ("!d", "https://duckduckgo.com/?q={}", "DuckDuckGo", "web", ("!ddg",)),
    ("!b", "https://www.bing.com/search?q={}", "Bing", "web", ("!bing",)),
    ("!br", "https://search.brave.com/search?q={}", "Brave", "web", ("!brave",)),
    ("!sp", "https://www.startpage.com/sp/search?query={}", "Startpage", "web", ()),
    ("!eco", "https://www.ecosia.org/search?q={}", "Ecosia", "web", ("!ecosia",)),
    ("!sx", "https://searx.be/search?q={}", "SearXNG", "web", ("!searx",)),

    # Encyclopedias, science, books
    ("!w", "https://en.wikipedia.org/w/index.php?search={}", "Wikipedia", "knowledge",
     ("!wiki",)),
    ("!wr", "https://ru.wikipedia.org/w/index.php?search={}", "Википедия", "knowledge",
     ("!ruwiki",)),
    ("!wt", "https://en.wiktionary.org/w/index.php?search={}", "Wiktionary", "knowledge",
     ("!wiktionary",)),
    ("!arxiv", "https://arxiv.org/search/?query={}&searchtype=all", "arXiv", "knowledge", ()),
    ("!scholar", "https://scholar.google.com/scholar?q={}", "Google Scholar",
     "knowledge", ("!science",)),
    ("!books", "https://www.google.com/search?tbm=bks&q={}", "Google Books",
     "knowledge", ()),
    ("!cve", "https://nvd.nist.gov/vuln/search/results?query={}", "CVE / NVD",
     "knowledge", ("!nvd",)),
    ("!wa", "https://www.wolframalpha.com/input?i={}", "Wolfram Alpha", "knowledge",
     ("!wolfram",)),

    # Dev
    ("!gh", "https://github.com/search?q={}", "GitHub", "dev", ("!github",)),
    ("!gl", "https://gitlab.com/search?search={}", "GitLab", "dev", ("!gitlab",)),
    ("!so", "https://stackoverflow.com/search?q={}", "Stack Overflow", "dev",
     ("!stack", "!stackoverflow")),
    ("!npm", "https://www.npmjs.com/search?q={}", "npm", "dev", ()),
    ("!pypi", "https://pypi.org/search/?q={}", "PyPI", "dev", ()),
    ("!crates", "https://crates.io/search?q={}", "crates.io", "dev", ("!cargo",)),
    ("!nuget", "https://www.nuget.org/packages?q={}", "NuGet", "dev", ()),
    ("!mvn", "https://search.maven.org/search?q={}", "Maven Central", "dev", ("!maven",)),
    ("!docker", "https://hub.docker.com/search?q={}", "Docker Hub", "dev", ()),
    ("!aur", "https://aur.archlinux.org/packages?K={}", "Arch AUR", "dev", ()),
    ("!mdn", "https://developer.mozilla.org/en-US/search?q={}", "MDN", "dev", ()),
    ("!docs", "https://devdocs.io/#q={}", "DevDocs", "dev", ("!devdocs",)),
    ("!caniuse", "https://caniuse.com/?search={}", "Can I use", "dev", ()),
    ("!hn", "https://hn.algolia.com/?q={}", "Hacker News", "dev", ("!news",)),
    # Product Hunt is about launches, not code — kept as its own little group
    ("!ph", "https://www.producthunt.com/search?q={}", "Product Hunt", "products", ()),

    # Video, music, streaming
    ("!yt", "https://www.youtube.com/results?search_query={}", "YouTube", "media",
     ("!youtube",)),
    ("!ytm", "https://music.youtube.com/search?q={}", "YouTube Music", "media", ()),
    ("!tw", "https://x.com/search?q={}", "X (Twitter)", "media", ("!x", "!twitter")),
    ("!tg", "https://t.me/s/{}", "Telegram", "media", ("!telegram",)),
    ("!spotify", "https://open.spotify.com/search/{}", "Spotify", "media", ()),
    ("!sc", "https://soundcloud.com/search?q={}", "SoundCloud", "media", ("!soundcloud",)),
    ("!lastfm", "https://www.last.fm/search?q={}", "Last.fm", "media", ()),
    ("!genius", "https://genius.com/search?q={}", "Genius (lyrics)", "media", ("!lyrics",)),
    ("!netflix", "https://www.netflix.com/search?q={}", "Netflix", "media", ()),
    ("!twitch", "https://www.twitch.tv/search?term={}", "Twitch", "media", ()),
    ("!imdb", "https://www.imdb.com/find/?q={}", "IMDb", "media", ()),
    ("!kp", "https://www.kinopoisk.ru/index.php?kp_query={}", "Кинопоиск", "media",
     ("!kinopoisk",)),
    ("!steam", "https://store.steampowered.com/search/?term={}", "Steam", "media", ()),

    # Maps, images, weather
    ("!maps", "https://www.google.com/maps/search/{}", "Google Maps", "geo", ("!map",)),
    ("!ymaps", "https://yandex.ru/maps/?text={}", "Яндекс Карты", "geo", ()),
    ("!osm", "https://www.openstreetmap.org/search?query={}", "OpenStreetMap", "geo", ()),
    ("!img", "https://www.google.com/search?tbm=isch&q={}", "Google Images", "geo",
     ("!images", "!pics")),
    ("!yimg", "https://yandex.ru/images/search?text={}", "Яндекс Картинки", "geo", ()),
    ("!unsplash", "https://unsplash.com/s/photos/{}", "Unsplash", "geo", ("!photo",)),
    ("!weather", "https://wttr.in/{}?format=4", "Weather", "geo", ("!wttr",)),

    # Shopping & jobs
    ("!amazon", "https://www.amazon.com/s?k={}", "Amazon", "shop", ("!amzn",)),
    ("!ebay", "https://www.ebay.com/sch/i.html?_nkw={}", "eBay", "shop", ()),
    ("!ali", "https://www.aliexpress.com/w/wholesale-{}.html", "AliExpress", "shop",
     ("!aliexpress",)),
    ("!ozon", "https://www.ozon.ru/search/?text={}", "Ozon", "shop", ()),
    ("!wb", "https://www.wildberries.ru/catalog/0/search.aspx?search={}", "Wildberries",
     "shop", ("!wildberries",)),
    ("!avito", "https://www.avito.ru/rossiya?q={}", "Avito", "shop", ()),
    ("!ymarket", "https://market.yandex.ru/search?text={}", "Яндекс Маркет", "shop",
     ("!market",)),
    ("!hh", "https://hh.ru/search/vacancy?text={}", "hh.ru", "shop", ("!jobs",)),

    # Russian social / media
    ("!vk", "https://vk.com/search?c[q]={}&c[section]=auto", "VK", "ru", ()),
    ("!habr", "https://habr.com/ru/search/?q={}", "Habr", "ru", ()),
    ("!pikabu", "https://pikabu.ru/search?q={}", "Pikabu", "ru", ()),
    ("!dtf", "https://dtf.ru/search?query={}", "DTF", "ru", ()),

    # Tools
    ("!translate", "https://translate.google.com/?text={}", "Google Translate",
     "tools", ("!tr",)),
    ("!deepl", "https://www.deepl.com/translator#auto/en/{}", "DeepL", "tools", ()),
    ("!ytr", "https://translate.yandex.ru/?text={}", "Яндекс Переводчик", "tools", ()),
    ("!regex", "https://regex101.com/?regex={}", "regex101", "tools", ()),
    ("!ip", "https://ipinfo.io/{}", "ipinfo.io", "tools", ()),
)

BANG_COMMANDS = {bang: url for bang, url, _name, _group, _aliases in BANG_TABLE}
BANG_NAMES = {bang: name for bang, _url, name, _group, _aliases in BANG_TABLE}
BANG_GROUPS = {bang: group for bang, _url, _name, group, _aliases in BANG_TABLE}
BANG_ALIASES = {
    alias: bang
    for bang, _url, _name, _group, aliases in BANG_TABLE
    for alias in aliases
}

SPECIAL_COMMANDS = {
    "!settings": "__settings__",
    "!confetti": "__confetti__",
    "!party": "__confetti__",
    "!focus": "__focus__",
    "!zen": "__zen__",
}

MAX_QUERY_LEN = 500

# ─── Calculator limits ──────────────────────────────────
# Without these a query such as "9**9**9**9" pins a CPU core (and, with
# waitress' four threads, takes the whole server down).
MAX_EXPR_LEN = 100
MAX_EXPONENT = 64
MAX_DEPTH = 20
MAX_ABS_RESULT = 1e18

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_CONSTANTS = {"pi": math.pi, "e": math.e}

_FUNCTIONS = {
    "abs": (abs, 1, 1),
    "round": (round, 1, 2),
    "sqrt": (math.sqrt, 1, 1),
    "log": (math.log, 1, 2),
    "log10": (math.log10, 1, 1),
    "sin": (math.sin, 1, 1),
    "cos": (math.cos, 1, 1),
    "tan": (math.tan, 1, 1),
    "min": (min, 1, 8),
    "max": (max, 1, 8),
}

# TLD must contain at least one letter: "1.5" is a number, not a host.
_HOSTNAME_RE = re.compile(r"^(?:[\w-]+\.)+[a-zA-Z]{2,}$")
_SCHEME_HOST_RE = re.compile(r"^[a-zA-Z][\w+.-]*://[^/\s]+")


def parse_query(query: str, default_engine: str = "google", bangs_enabled: bool = True):
    query = query.strip()

    if not query:
        return {"type": "empty"}

    lower = query.lower()
    for cmd, action in SPECIAL_COMMANDS.items():
        if lower == cmd:
            return {"type": "command", "action": action}

    # Exact word only: a URL such as github.com/dimasbotyara/… must open the
    # repo, not the easter egg (that used to win over URL detection).
    if "dimasbotyara" in lower.split() and not is_url(query):
        return {"type": "easter_egg"}

    if bangs_enabled:
        parts = query.split(None, 1)
        token = parts[0].lower()
        # An alias (``!wiki``) behaves exactly like its canonical bang (``!w``)
        bang = token if token in BANG_COMMANDS else BANG_ALIASES.get(token)
        if bang:
            search_text = parts[1] if len(parts) > 1 else ""
            if search_text:
                url = BANG_COMMANDS[bang].format(quote_plus(search_text))
                return {
                    "type": "redirect",
                    "url": url,
                    "bang": bang,
                    "bang_name": BANG_NAMES[bang],
                }
            # A bare "!w" clears the field: the list of bangs is the answer here
            return {"type": "bang_hint", "query": token}

    # Unit conversion first: "5 m to ft" is not a URL either, and it must not
    # be swallowed by the calculator.
    conversion = try_convert_units(query)
    if conversion:
        return {
            "type": "conversion",
            **conversion,
            "search_url": search_url(query, default_engine),
        }

    # Calculator next: "1.5" and "2.0" are numbers, not domains.
    calc_result = try_calculate(query)
    if calc_result is not None:
        return {
            "type": "calculator",
            "expression": query,
            "result": calc_result,
            "search_url": search_url(query, default_engine),
        }

    if is_url(query):
        url = query if _SCHEME_HOST_RE.match(query) else "https://" + query
        return {"type": "redirect", "url": url}

    color = try_parse_color(query)
    if color:
        return {
            "type": "color",
            "color": color,
            "search_url": search_url(query, default_engine),
        }

    return {"type": "redirect", "url": search_url(query, default_engine)}


def search_url(query: str, engine: str = "google") -> str:
    """Build a search URL with the query properly percent-encoded."""
    template = SEARCH_ENGINES.get(engine, SEARCH_ENGINES["google"])
    return template.format(quote_plus(query))


def is_url(text: str) -> bool:
    """True for hostname[:port][/path] or an explicit http(s) URL."""
    text = text.strip()
    if not text or any(c.isspace() for c in text):
        return False

    if _SCHEME_HOST_RE.match(text):
        parsed = urlparse(text)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)

    match = re.match(r"^([^/:]+)(?::\d{1,5})?(?:/[^\s]*)?$", text)
    if not match:
        return False

    host = match.group(1)
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass

    if host.lower() == "localhost":
        return True
    return bool(_HOSTNAME_RE.match(host))


def try_calculate(expr: str):
    """Evaluate an arithmetic expression without eval().

    Uses a whitelisted AST walk with hard limits on depth, exponent size and
    the magnitude of intermediate values, so a malicious query cannot burn CPU.
    """
    expr = expr.strip()
    if not expr or len(expr) > MAX_EXPR_LEN:
        return None
    if not any(c.isdigit() for c in expr):
        return None
    # Require an operator or a function call — a bare number stays a search
    if not any(op in expr for op in "+-*/%^") and "(" not in expr:
        return None

    normalized = expr.replace("^", "**")

    try:
        tree = ast.parse(normalized, mode="eval")
        result = _eval_node(tree.body, 0)
    except (SyntaxError, ValueError, TypeError, ZeroDivisionError, OverflowError,
            RecursionError, MemoryError):
        return None

    if isinstance(result, complex) or isinstance(result, bool):
        return None
    if not isinstance(result, (int, float)):
        return None
    if isinstance(result, float) and (math.isnan(result) or math.isinf(result)):
        return None
    if abs(result) > MAX_ABS_RESULT:
        return None

    if isinstance(result, float) and result == int(result):
        return str(int(result))
    if isinstance(result, float):
        return f"{result:.10g}"
    return str(result)


def _eval_node(node, depth: int):
    if depth > MAX_DEPTH:
        raise ValueError("expression too deep")

    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        raise ValueError("unsupported constant")

    if isinstance(node, ast.BinOp):
        op = _BIN_OPS.get(type(node.op))
        if op is None:
            raise ValueError("unsupported operator")
        left = _eval_node(node.left, depth + 1)
        right = _eval_node(node.right, depth + 1)
        if isinstance(node.op, ast.Pow):
            if abs(right) > MAX_EXPONENT:
                raise ValueError("exponent too large")
            if abs(left) > MAX_ABS_RESULT:
                raise ValueError("base too large")
        value = op(left, right)
        if isinstance(value, (int, float)) and abs(value) > MAX_ABS_RESULT * 10:
            raise ValueError("result too large")
        return value

    if isinstance(node, ast.UnaryOp):
        op = _UNARY_OPS.get(type(node.op))
        if op is None:
            raise ValueError("unsupported unary operator")
        return op(_eval_node(node.operand, depth + 1))

    if isinstance(node, ast.Name):
        if node.id in _CONSTANTS:
            return _CONSTANTS[node.id]
        raise ValueError("unknown name")

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCTIONS:
            raise ValueError("unsupported function")
        if node.keywords:
            raise ValueError("keyword arguments not allowed")
        func, min_args, max_args = _FUNCTIONS[node.func.id]
        if not min_args <= len(node.args) <= max_args:
            raise ValueError("bad arity")
        args = [_eval_node(a, depth + 1) for a in node.args]
        return func(*args)

    raise ValueError("unsupported expression")


def try_parse_color(text: str) -> str | None:
    match = re.match(r'^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$', text.strip())
    if match:
        return text.strip()
    return None


def try_convert_units(text: str) -> dict | None:
    """Unit conversion preview (see unit_converter.py for the unit tables)."""
    conversion = convert_units(text)
    if not conversion:
        return None
    return {
        "value": conversion["value"],
        "from_unit": conversion["from_unit"],
        "to_unit": conversion["to_unit"],
        "result": conversion["result"],
        "rate": conversion["rate"],
        "category": conversion["category"],
        "formatted": conversion["formatted"],
    }


def get_engines_list():
    return [
        {"id": "google", "name": "Google", "icon": "󰊭"},
        {"id": "yandex", "name": "Yandex", "icon": "Y"},
        {"id": "duckduckgo", "name": "DuckDuckGo", "icon": "󰇥"},
    ]


def get_bangs_list():
    """Bang commands with the metadata the hint UI needs."""
    return [
        {
            "bang": bang,
            "url": url,
            "name": BANG_NAMES[bang],
            "group": BANG_GROUPS[bang],
            "aliases": [a for a, target in BANG_ALIASES.items() if target == bang],
        }
        for bang, url in BANG_COMMANDS.items()
    ]
