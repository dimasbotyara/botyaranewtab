"""Unit converter: the value maths, the parsing and the human formatting.

The old converter was a 16-entry pair table; these tests pin the behaviour of
the replacement (``unit_converter.py``) so a refactor cannot silently bring
back the quirks: no ``5 km to cm``, no Russian units, ``e+05`` results and a
broken temperature offset.
"""

import math

import pytest

from unit_converter import convert_units, format_number


# ─── value correctness ───────────────────────────────────────────────────────

@pytest.mark.parametrize("query, expected", [
    ("5 km to miles", 5 * 1000 / 1609.344),
    ("5 miles to km", 5 * 1609.344 / 1000),
    ("5 km to m", 5000),
    ("2 m to cm", 200),
    ("5 kg to lbs", 5 / 0.45359237),
    ("1 lb to kg", 0.45359237),
    ("100 gb to mb", 102400),
    ("1 tb to gb", 1024),
    ("60 mph to kmh", 60 * 0.44704 * 3.6),
    ("1 atm to psi", 101325 / 6894.757293168),
    ("1 kcal to kj", 4.184),
    ("2 h to min", 120),
])
def test_conversion_values(query, expected):
    result = convert_units(query)
    assert result is not None, query
    assert result["result_number"] == pytest.approx(expected, rel=1e-9)


@pytest.mark.parametrize("query, expected", [
    ("100 c to f", 212),
    ("0 c to f", 32),
    ("-40 c to f", -40),
    ("-40 f to c", -40),
    ("0 k to c", -273.15),
    ("72 f to c", 22.222222222222221),
    ("273.15 k to c", 0),
])
def test_temperature_is_affine_not_a_factor(query, expected):
    assert convert_units(query)["result_number"] == pytest.approx(expected)


def test_temperature_has_no_meaningless_rate():
    """"1 °C = 33.8 °F" is not a rate anyone wants to see."""
    assert convert_units("100 c to f")["rate"] is None


# ─── parsing ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("query", [
    "5 km to miles",
    "5km to miles",
    "5  km   to   miles",
    "5 KM TO MILES",
    "convert 5 km to miles",
    "5 km -> miles",
    "5 km in miles",
    "5 km into miles",
    "5 км в мили",
    "5 километров в мили",
    " 5 km to miles ",
])
def test_spellings_of_the_same_query_agree(query):
    result = convert_units(query)
    assert result is not None, query
    assert result["formatted"] == "5 km = 3.10686 mi"


@pytest.mark.parametrize("query", [
    "5 fl oz to ml",
    "2 sq ft to m2",
    "1 cubic meter to l",
    "30 degrees celsius to fahrenheit",
    "180 градусов в радианы",
    "2 недели в дни",
    "5 суток в часы",
    "3,5 kg to lb",
    "1 000 м в км",
])
def test_multi_word_and_localised_units(query):
    assert convert_units(query) is not None, query


def test_decimal_comma_and_thousands_separator():
    assert convert_units("3,5 kg to lb")["value"] == "3.5"
    assert convert_units("1 000 м в км")["result_number"] == 1


@pytest.mark.parametrize("query", [
    "", "   ", "hello world", "5", "5 to", "to m",
    "5 kg to km",          # different categories: that is a search, not an answer
    "5 km to miles to km",  # not a single conversion
    "1.5.5 km to miles",
    "5 m to",
    "x" * 200,
])
def test_non_conversions_return_none(query):
    assert convert_units(query) is None


def test_same_unit_is_not_hijacked():
    """`5 m to m` shall not steal a search — and if it does convert, 5 == 5."""
    result = convert_units("5 m to m")
    assert result is None or result["result_number"] == 5


# ─── formatting ─────────────────────────────────────────────────────────────

def test_no_scientific_notation_spam():
    assert convert_units("1000 gb to mb")["result"] == "1024000"
    assert convert_units("100 gb to mb")["result"] == "102400"
    assert "e" not in convert_units("100 gb to mb")["result"]


def test_small_values_use_readable_scientific_notation():
    result = convert_units("0.000001 km to miles")["result"]
    assert result == "6.21371e-7"     # not "6.21371e--07"
    assert "--" not in result


def test_format_number_rounds_trailing_zeros():
    assert format_number(1.0) == "1"
    assert format_number(0.5) == "0.5"
    assert format_number(1 / 3) == "0.333333"
    assert format_number(0) == "0"
    assert format_number(float("nan")) == "—"


def test_conversion_payload_shape():
    result = convert_units("5 km to miles")
    for key in ("value", "from_unit", "to_unit", "result", "rate", "category", "formatted"):
        assert key in result
    assert result["category"] == "length"
    assert result["formatted"] == f"{result['value']} {result['from_unit']} = "\
                                   f"{result['result']} {result['to_unit']}"


# ─── robustness ─────────────────────────────────────────────────────────────

def test_fuzz_never_raises():
    import random
    import string

    random.seed(1234)
    alphabet = string.ascii_letters + string.digits + " .,-+/°№%ёЁкмвтг()"
    for _ in range(2000):
        query = "".join(random.choice(alphabet) for _ in range(random.randint(0, 40)))
        convert_units(query)   # no exception, that is the assertion


def test_long_queries_are_rejected_quickly():
    assert convert_units("9" * 80) is None
    assert convert_units("5 m to " + "x" * 200) is None


def test_math_module_is_finite_checked():
    result = convert_units("1e308 ly to km")
    assert result is None or math.isfinite(result["result_number"])


# ─── 0.3.1: "слипшиеся" единицы и стрелка ">" ─────────────────────────────

@pytest.mark.parametrize("query", [
    "100 мб в гб",
    "100мб в гб",
    "100мб>гб",
    "100 мб>гб",
    "100мб > гб",
    "100мб→гб",
    "100 mb>gb",
    "100MB>GB",
])
def test_glued_units_and_arrow_forms(query):
    result = convert_units(query)
    assert result is not None, query
    assert result["result_number"] == pytest.approx(100 / 1024)
    assert result["formatted"] == "100 MB = 0.0976562 GB"


@pytest.mark.parametrize("query, expected", [
    ("1 гб>мб", "1 GB = 1024 MB"),
    ("0,5 тб>гб", "0.5 TB = 512 GB"),
    ("5км>мили", "5 km = 3.10686 mi"),
    ("5 km->miles", "5 km = 3.10686 mi"),
    ("5км->мили", "5 km = 3.10686 mi"),
    ("250мл>л", "250 mL = 0.25 L"),
])
def test_arrow_conversions_keep_working_with_glued_units(query, expected):
    assert convert_units(query)["formatted"] == expected


@pytest.mark.parametrize("query", [
    "5 cats: dogs",       # punctuation in the "units" is not a conversion
    "5 a`b to c",
    "5 m to `x`",
    "100мб>>гб",          # two arrows is a typo, not a conversion
])
def test_punctuation_junk_is_not_a_conversion(query):
    assert convert_units(query) is None


def test_plain_greater_than_does_not_break_the_calculator_queries():
    """"5>3" is a comparison, not a conversion — no unit, no answer."""
    assert convert_units("5>3") is None
