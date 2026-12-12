"""Unit converter — the brain behind ``5 km to miles``.

Design goals (this replaces the old 16-entry ``UNIT_CONVERSIONS`` dict):

* **One base unit per category** instead of hand-written pairs. Adding a unit
  is one line, and every unit in a category can be converted to every other
  one (``5 km to cm`` used to return nothing).
* **Aliases, including Russian** — ``5 км в мили``, ``100 °F в °C``,
  ``2 фунта в кг``. The app ships a Russian UI, so the search bar should
  understand the same words.
* **Affine units** (temperature) handled properly: ``-40 °C = -40 °F``
  and ``0 K = -273.15 °C`` are not factors.
* **Human-friendly numbers** — ``100 gb to mb`` is ``102400``, not
  ``1.024e+05``.
* **Typed errors**: an unknown or mismatched unit returns ``None`` so the
  search falls back to a normal web search instead of hijacking the query.

The public entry point is :func:`convert_units`.
"""

from __future__ import annotations

import math
import re

# ─── Unit tables ─────────────────────────────────────────────────────────────
# UNITS[category][canonical] = (factor_to_base, display_symbol, aliases)
#
# `factor` is how many base units one of this unit is worth, so a conversion
# is simply `value * from.factor / to.factor`.

_UNIT_TABLE: dict[str, dict[str, tuple[float, str, tuple[str, ...]]]] = {
    "length": {
        "m": (1.0, "m", (
            "meter", "meters", "metre", "metres",
            "м", "метр", "метра", "метров", "метры",
        )),
        "km": (1000.0, "km", (
            "kilometer", "kilometers", "kilometre", "kilometres",
            "км", "километр", "километра", "километров", "километры",
        )),
        "cm": (0.01, "cm", (
            "centimeter", "centimeters", "centimetre", "centimetres",
            "см", "сантиметр", "сантиметра", "сантиметров", "сантиметры",
        )),
        "mm": (0.001, "mm", (
            "millimeter", "millimeters", "millimetre", "millimetres",
            "мм", "миллиметр",
        )),
        "um": (1e-6, "µm", ("micrometer", "micrometers", "micron", "microns",
                            "мкм", "микрон")),
        "nm": (1e-9, "nm", ("nanometer", "nanometers", "нм", "нанометр")),
        "mi": (1609.344, "mi", (
            "mile", "miles", "mi", "миля", "мили", "миль", "милю",
            "майл", "майлов",
        )),
        "yd": (0.9144, "yd", ("yard", "yards", "ярд", "ярда", "ярдов", "ярды")),
        "ft": (0.3048, "ft", (
            "foot", "feet", "фут", "фута", "футов", "футы",
        )),
        "in": (0.0254, "in", (
            "inch", "inches", "дюйм", "дюйма", "дюймов", "дюймы",
        )),
        "nmi": (1852.0, "nmi", (
            "nauticalmile", "nauticalmiles", "миляморская", "морскаямиля",
        )),
        "au": (149597870700.0, "au", (
            "astronomicalunit", "astronomicalunits", "ае",
        )),
        "ly": (9.4607304725808e15, "ly", ("lightyear", "lightyears",
                                          "световойгод")),
    },
    "mass": {
        "kg": (1.0, "kg", (
            "kilogram", "kilograms", "kilogramme", "kg",
            "кг", "килограмм", "килограмма", "килограммов", "килограммы",
        )),
        "g": (0.001, "g", (
            "gram", "grams", "gramme", "г", "грамм", "грамма", "граммов",
            "граммы",
        )),
        "mg": (1e-6, "mg", ("milligram", "milligrams", "мг", "миллиграмм")),
        "t": (1000.0, "t", (
            "tonne", "tonnes", "ton", "tons",
            "т", "тонна", "тонны", "тонн",
        )),
        "lb": (0.45359237, "lb", (
            "pound", "pounds", "lbs", "фунт", "фунта", "фунтов", "фунты",
        )),
        "oz": (0.028349523125, "oz", ("ounce", "ounces", "унция", "унции")),
        "st": (6.35029318, "st", ("stone", "stones", "стоун")),
    },
    "area": {
        "m2": (1.0, "m²", (
            "m2", "sqm", "квм", "м2", "квадратныйметр", "квадратныхметров",
        )),
        "km2": (1e6, "km²", ("km2", "sqkm", "квкм", "км2")),
        "cm2": (1e-4, "cm²", ("cm2", "sqcm", "см2", "квсм")),
        "ha": (10000.0, "ha", ("hectare", "hectares", "га", "гектар", "сотка",
                               "соток")),
        "acre": (4046.8564224, "ac", ("acres", "акр", "акров")),
        "ft2": (0.09290304, "ft²", ("ft2", "sqft", "квфут")),
        "in2": (0.00064516, "in²", ("in2", "sqin", "квдюйм")),
        "yd2": (0.83612736, "yd²", ("yd2", "sqyd", "квярд")),
        "mi2": (2589988.110336, "mi²", ("mi2", "sqmi", "квмиля")),
    },
    "volume": {
        "l": (1.0, "L", (
            "liter", "liters", "litre", "litres", "л", "литр", "литра",
            "литров", "литры",
        )),
        "ml": (0.001, "mL", ("milliliter", "milliliters", "millilitre", "мл",
                             "миллилитр")),
        "m3": (1000.0, "m³", ("m3", "кубм", "кубометр", "кубическийметр")),
        "cm3": (0.001, "cm³", ("cm3", "cc", "см3", "кубсм")),
        "gal": (3.785411784, "gal", ("gallon", "gallons", "галлон", "галлона",
                                     "галлоны", "галлонов")),
        "gal_uk": (4.54609, "gal(UK)", (
            "imperialgallon", "ukgallon", "imperialgallons",
            "английскийгаллон", "имперскийгаллон", "имперскиегаллоны",
        )),
        "qt": (0.946352946, "qt", ("quart", "quarts", "кварта", "кварты")),
        "pt": (0.473176473, "pt", ("pint", "pints", "пинта", "пинты")),
        "cup": (0.2365882365, "cup", ("cups", "чашка", "чашки", "стакан")),
        "floz": (0.0295735295625, "fl oz", (
            "floz", "fluidounce", "fluidounces", "жидкаяунция",
        )),
        "tbsp": (0.01478676478125, "tbsp", ("tablespoon", "tablespoons",
                                           "столоваяложка")),
        "tsp": (0.00492892159375, "tsp", ("teaspoon", "teaspoons", "чайнаяложка")),
    },
    "speed": {
        "mps": (1.0, "m/s", ("m/s", "mps", "м/с", "метрвсекунду")),
        "kmh": (1 / 3.6, "km/h", (
            "km/h", "kmh", "kph", "км/ч", "кмч", "километроввчас",
        )),
        "mph": (0.44704, "mph", ("mi/h", "миль/ч", "мильвчас")),
        "fps": (0.3048, "ft/s", ("ft/s", "фт/с")),
        "knot": (0.5144444444444445, "kn", (
            "knots", "kn", "kt", "узел", "узла", "узлов",
        )),
        "kms": (1000.0, "km/s", ("km/s", "км/с")),
    },
    "time": {
        "s": (1.0, "s", (
            "sec", "secs", "second", "seconds", "с", "сек", "секунда",
            "секунды", "секунд", "секунду",
        )),
        "ms": (0.001, "ms", ("millisecond", "milliseconds", "мс",
                             "миллисекунда")),
        "min": (60.0, "min", (
            "minute", "minutes", "mins", "мин", "минута", "минуты", "минут",
            "минуту",
        )),
        "h": (3600.0, "h", (
            "hour", "hours", "hr", "hrs", "ч", "час", "часа", "часов",
            "часы",
        )),
        "day": (86400.0, "d", ("days", "д", "день", "дня", "дней", "дни",
                               "сутки", "суток")),
        "week": (604800.0, "wk", ("weeks", "неделя", "недели", "недель",
                                  "неделю", "недели")),
        "month": (2629746.0, "mo", ("months", "месяц", "месяца", "месяцев",
                                    "месяцы")),
        "year": (31556952.0, "yr", ("years", "yr", "год", "года", "лет",
                                    "годы")),
    },
    "data": {
        "byte": (1.0, "B", ("bytes", "байт", "байта", "байтов", "б")),
        "bit": (0.125, "bit", ("bits", "бит", "бита", "битов")),
        "kb": (1024.0, "KB", (
            "kilobyte", "kilobytes", "кб", "килобайт", "kib", "kibibyte",
        )),
        "mb": (1024.0 ** 2, "MB", (
            "megabyte", "megabytes", "мб", "мегабайт", "mib", "mebibyte",
        )),
        "gb": (1024.0 ** 3, "GB", (
            "gigabyte", "gigabytes", "гб", "гигабайт", "gib", "gibibyte",
        )),
        "tb": (1024.0 ** 4, "TB", (
            "terabyte", "terabytes", "тб", "терабайт", "tib", "tebibyte",
        )),
        "pb": (1024.0 ** 5, "PB", (
            "petabyte", "petabytes", "пб", "петабайт", "pib", "pebibyte",
        )),
    },
    "pressure": {
        "pa": (1.0, "Pa", ("па", "паскаль")),
        "kpa": (1000.0, "kPa", ("кпа", "килопаскаль")),
        "mpa": (1e6, "MPa", ("мпа", "мегапаскаль")),
        "bar": (100000.0, "bar", ("bars", "бар", "бара")),
        "mbar": (100.0, "mbar", ("мбар", "миллибар")),
        "atm": (101325.0, "atm", ("атм", "атмосфера")),
        "psi": (6894.757293168, "psi", ("пси",)),
        "mmhg": (133.322387415, "mmHg", ("ммртст", "торр", "torr")),
    },
    "energy": {
        "j": (1.0, "J", ("дж", "джоуль", "joule", "joules")),
        "kj": (1000.0, "kJ", ("кдж", "килоджоуль")),
        "cal": (4.184, "cal", ("калория", "калорий", "calorie", "calories")),
        "kcal": (4184.0, "kcal", ("ккал", "килокалория", "kilocalorie")),
        "wh": (3600.0, "Wh", ("втч", "ваттчас")),
        "kwh": (3.6e6, "kWh", ("квтч", "киловаттчас")),
        "ev": (1.602176634e-19, "eV", ("эв", "электронвольт")),
        "btu": (1055.05585262, "BTU", ("бте",)),
    },
    "power": {
        "w": (1.0, "W", ("вт", "ватт", "watt", "watts")),
        "kw": (1000.0, "kW", ("квт", "киловатт", "kilowatt")),
        "hp": (745.6998715822702, "hp", ("лс", "лошадинаясила",
                                        "horsepower")),
    },
    "angle": {
        "rad": (1.0, "rad", ("рад", "радиан", "радиана", "радианы",
                             "radian", "radians")),
        "deg": (math.pi / 180, "°", (
            "degree", "degrees", "deg", "градус", "градуса", "градусов",
        )),
        "grad": (math.pi / 200, "grad", ("gon", "град", "гонад")),
        "turn": (2 * math.pi, "turn", ("turns", "оборот", "оборота")),
    },
    "force": {
        "n": (1.0, "N", ("н", "ньютон", "newton", "newtons")),
        "kilonewton": (1000.0, "kN", ("kn", "кн", "килоньютон")),
        "kgf": (9.80665, "kgf", ("кгс", "килограммсила")),
        "lbf": (4.4482216152605, "lbf", ("фунтсила",)),
    },
}

# Temperature is affine (offset + scale), so it gets its own table:
# canonical → (to_celsius, from_celsius, symbol, aliases)
_TEMPERATURES: dict[str, tuple] = {
    "c": (
        lambda x: x,
        lambda x: x,
        "°C",
        ("c", "°c", "celsius", "celcius", "centigrade",
         "ц", "°ц", "цельсий", "цельсия", "градусовцельсия"),
    ),
    "f": (
        lambda x: (x - 32) * 5 / 9,
        lambda x: x * 9 / 5 + 32,
        "°F",
        ("f", "°f", "fahrenheit", "ф", "°ф", "фаренгейт", "фаренгейта"),
    ),
    "k": (
        lambda x: x - 273.15,
        lambda x: x + 273.15,
        "K",
        ("k", "°k", "kelvin", "кельвин", "кельвина", "к"),
    ),
}

CATEGORIES = tuple(_UNIT_TABLE) + ("temperature",)

# alias → (category, canonical)
_ALIASES: dict[str, tuple[str, str]] = {}
for _category, _units in _UNIT_TABLE.items():
    for _canonical, (_factor, _symbol, _names) in _units.items():
        _ALIASES.setdefault(_canonical, (_category, _canonical))
        for _name in _names:
            _ALIASES.setdefault(_name, (_category, _canonical))
for _canonical, (_to_c, _from_c, _symbol, _names) in _TEMPERATURES.items():
    for _name in _names:
        _ALIASES.setdefault(_name, ("temperature", _canonical))

# Words that must be glued back together before the query is parsed, so that
# "5 fl oz to ml" and "5 кв. м в м2" reach the alias table as one token.
# Applied longest-first so "square meters" is not clipped to "square meter"s.
_PHRASE_FIXES = (
    ("square meter", "sqm"),
    ("square meters", "sqm"),
    ("square metre", "sqm"),
    ("square metres", "sqm"),
    ("square kilometer", "sqkm"),
    ("square kilometers", "sqkm"),
    ("square kilometre", "sqkm"),
    ("square kilometres", "sqkm"),
    ("square centimeter", "sqcm"),
    ("square centimeters", "sqcm"),
    ("square foot", "sqft"),
    ("square feet", "sqft"),
    ("square inch", "sqin"),
    ("square inches", "sqin"),
    ("square yard", "sqyd"),
    ("square yards", "sqyd"),
    ("square mile", "sqmi"),
    ("square miles", "sqmi"),
    ("sq. m", "sqm"),
    ("sq.m", "sqm"),
    ("sq m", "sqm"),
    ("sq. ft", "sqft"),
    ("sq.ft", "sqft"),
    ("sq ft", "sqft"),
    ("sq. km", "sqkm"),
    ("sq.km", "sqkm"),
    ("sq km", "sqkm"),
    ("sq. in", "sqin"),
    ("sq.in", "sqin"),
    ("sq in", "sqin"),
    ("cubic meter", "m3"),
    ("cubic meters", "m3"),
    ("cubic metre", "m3"),
    ("cubic metres", "m3"),
    ("cubic centimeter", "cm3"),
    ("cubic centimeters", "cm3"),
    ("fluid ounce", "floz"),
    ("fluid ounces", "floz"),
    ("fl oz", "floz"),
    ("fl. oz", "floz"),
    ("nautical mile", "nauticalmile"),
    ("nautical miles", "nauticalmile"),
    ("light year", "lightyear"),
    ("light years", "lightyear"),
    ("astronomical unit", "astronomicalunit"),
    ("astronomical units", "astronomicalunit"),
    ("imperial gallon", "imperialgallon"),
    ("imperial gallons", "imperialgallon"),
    ("horse power", "horsepower"),
    ("километр в час", "км/ч"),
    ("километров в час", "км/ч"),
    ("метр в секунду", "м/с"),
    ("миль в час", "миль/ч"),
    ("кв. м", "квм"),
    ("кв.м", "квм"),
    ("кв. км", "квкм"),
    ("кв.км", "квкм"),
    ("кв. см", "см2"),
    ("кв.см", "см2"),
    ("куб. м", "кубм"),
    ("куб.м", "кубм"),
    ("морская миля", "морскаямиля"),
    ("морских миль", "морскаямиля"),
    ("световой год", "световойгод"),
    ("сутки", "день"),
    ("суток", "день"),
    ("мм рт. ст.", "ммртст"),
    ("мм рт ст", "ммртст"),
    ("лошадиная сила", "лошадинаясила"),
    ("лошадиных сил", "лошадинаясила"),
)

_PHRASES_BY_LENGTH = tuple(sorted(_PHRASE_FIXES, key=lambda pair: -len(pair[0])))

# "to", "in" and "в" all mean the same thing here. `into`/`as` are what people
# type when they are half-thinking, and they are unambiguous.
_CONNECTORS = ("to", "in", "into", "as", "в", "во")

# Prefixes people put in front of the query.
_PREFIXES = (
    "convert ", "conv ", "перевести ", "переведи ", "конвертировать ",
    "сколько ", "сколько будет ", "convert_", "конвертер ",
)

# Every way people draw "becomes". A bare ">" is the one people actually type
# on a phone: "100мб>гб" — and `->` has to be listed before `>` or the hyphen
# would be left dangling in front of the unit.
_ARROWS = (
    "->", "=>", "→", "⟶", "⇒", "—>", "-->", "⟹", "↦",
    ">", "≻", "»", "→",
)

# A unit token may contain letters (any script), digits, /, ², ³, . and °.
# Everything else is shell/punctuation noise (`` , `! ? ( ) [ ] { } * & | ; : )
_UNIT_TOKEN_RE = re.compile(r"^[\w/.\-°²³]+$", re.UNICODE)

_NUMBER = r"[-+]?(?:\d+(?:[.,]\d*)?|[.,]\d+)"

_QUERY_RE = re.compile(
    r"^(?P<num>" + _NUMBER + r")\s*(?P<from>\S+?)\s*"
    r"(?P<conn>" + "|".join(_CONNECTORS) + r")\s*(?P<to>\S+)$",
    re.IGNORECASE,
)

MAX_QUERY_LEN = 80


def _normalize(text: str) -> str:
    """Lowercase, fix arrows/degree signs and glue multi-word units."""
    text = text.strip().lower()
    text = text.replace("℃", "c").replace("℉", "f")
    text = text.replace("²", "2").replace("³", "3")
    text = text.replace("\u00a0", " ")

    for arrow in _ARROWS:
        text = text.replace(arrow, " to ")

    # "180 градусов" / "180 degrees" on their own are angle degrees
    text = re.sub(
        r"(-?[\d.,]+)\s*(?:градус(?:а|ов)?|degrees?|deg\.?)(?=\s|$)",
        lambda m: f"{m.group(1)} deg",
        text,
    )
    # "100 градусов фаренгейта", "30 degrees celsius" → "100 f", "30 c"
    text = re.sub(
        r"(-?[\d.,]+)\s*(?:градус(?:а|ов)?|degrees?|deg\.?)\s*"
        r"(цельси(?:я|й)|celsius|фаренгейта|fahrenheit|кельвина|kelvin|[cfk])\b",
        lambda m: f"{m.group(1)} {m.group(2)[0]}",
        text,
    )

    for phrase, replacement in _PHRASES_BY_LENGTH:
        text = text.replace(phrase, replacement)

    text = re.sub(r"\s+", " ", text)
    # "1 000 м" — a space as a thousands separator
    text = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", "", text)
    # "5км", "5 км", "5km" all end up as "5 × km"
    text = re.sub(r"(?<=\d)(?=[^\d\s.,])", " ", text)
    return text.strip()


def _parse_number(raw: str) -> float | None:
    """'5', '5,5', '1 000'... → float; None if it is not a number."""
    text = raw.strip()
    # 1,000 / 1 000 are thousands separators, 5,5 is a decimal comma
    if re.fullmatch(r"[-+]?\d{1,3}(,\d{3})+", text):
        text = text.replace(",", "")
    else:
        text = text.replace(",", ".")
    try:
        value = float(text)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    return value


def _scientific(value: float, digits: int = 5) -> str:
    """Trimmed scientific notation: 6.21371e-7, never 6.21371e--7."""
    mantissa, exponent = f"{value:.{digits}e}".split("e")
    mantissa = mantissa.rstrip("0").rstrip(".")
    return f"{mantissa}e{int(exponent):+d}"


def format_number(value: float, sig: int = 6) -> str:
    """Readable number: no 1.024e+05, no 0.30000000000000004."""
    if value == 0:
        return "0"
    if not math.isfinite(value):
        return "—"

    magnitude = abs(value)
    if magnitude >= 1e15 or magnitude < 1e-6:
        return _scientific(value)

    # Whole numbers stay whole: 1000 GB → "1024000 MB", never "1.024e+6 MB"
    rounded = round(value)
    if abs(value - rounded) < 1e-9 * max(1.0, magnitude) and abs(rounded) < 1e15:
        return str(int(rounded))

    text = f"{value:.{sig}g}"
    if "e" in text:   # 1e+12 and friends
        return _scientific(value, digits=max(sig - 1, 1))
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def _lookup(unit: str) -> tuple[str, str] | None:
    """Alias → (category, canonical) with punctuation tolerance."""
    token = unit.strip().lower().replace("°", "").replace(".", "")
    token = token.replace(" ", "")
    if not token:
        return None
    if token in _ALIASES:
        return _ALIASES[token]
    # "°c" lost its degree above; try the raw form too
    return _ALIASES.get(unit.strip().lower())


def _display(unit: str, category: str) -> str:
    """Symbol shown in the result ("mi", "°C", "GB")."""
    if category == "temperature":
        return _TEMPERATURES[unit][2]
    return _UNIT_TABLE[category][unit][1]


def _convert_temperature(value: float, from_unit: str, to_unit: str) -> float:
    to_celsius = _TEMPERATURES[from_unit][0]
    from_celsius = _TEMPERATURES[to_unit][1]
    return from_celsius(to_celsius(value))


def convert_units(text: str) -> dict | None:
    """Convert a free-form query such as ``5 km to miles``.

    Returns ``None`` when the text is not a conversion query, or when the two
    units belong to different categories (``5 kg to km`` is not an answer, it
    is a search).
    """
    if not text or not isinstance(text, str):
        return None
    text = text.strip()
    if len(text) > MAX_QUERY_LEN:
        return None

    normalized = _normalize(text)
    for prefix in _PREFIXES:
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix):].strip()
            break

    match = _QUERY_RE.match(normalized)
    if not match:
        return None

    value = _parse_number(match.group("num"))
    if value is None:
        return None

    if not _UNIT_TOKEN_RE.match(match.group("from")) or \
            not _UNIT_TOKEN_RE.match(match.group("to")):
        # "5 cats: dogs" / "5 `rm -rf` to x" is a search, not a conversion
        return None

    source = _lookup(match.group("from"))
    target = _lookup(match.group("to"))
    if not source or not target:
        return None

    category, from_unit = source
    target_category, to_unit = target
    if category != target_category:
        return None

    if category == "temperature":
        result = _convert_temperature(value, from_unit, to_unit)
        unit_rate = _convert_temperature(1, from_unit, to_unit) - _convert_temperature(0, from_unit, to_unit)
    else:
        from_factor = _UNIT_TABLE[category][from_unit][0]
        to_factor = _UNIT_TABLE[category][to_unit][0]
        result = value * from_factor / to_factor
        unit_rate = from_factor / to_factor

    if not math.isfinite(result):
        return None

    from_symbol = _display(from_unit, category)
    to_symbol = _display(to_unit, category)

    # "1 °C = 33.8 °F" is confusing for offsets, so temperature never gets a
    # rate — only the converted value.
    rate = None if category == "temperature" else format_number(unit_rate)

    return {
        "value": format_number(value),
        "from_unit": from_symbol,
        "to_unit": to_symbol,
        "from_key": from_unit,
        "to_key": to_unit,
        "result": format_number(result),
        "result_number": result,
        "rate": rate,
        "scale": unit_rate,
        "category": category,
        "formatted": (
            f"{format_number(value)} {from_symbol} = "
            f"{format_number(result)} {to_symbol}"
        ),
    }
