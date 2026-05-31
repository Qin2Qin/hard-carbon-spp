"""Tests for the provenance verifier.

The verifier's job is to confirm each row traces to its source PDF. These check the
two matching rules in isolation, with no PDF fixtures: the quote match must survive
the spacing and punctuation that PDF text extraction mangles, and the number fallback
must find a reported value's digits while rejecting short or absent ones.
"""

from src.verify_provenance import _norm, quote_in_pdf, _key_number_in_pdf


def test_quote_found_when_present():
    pdf = _norm("The initial coulombic efficiency reached 82.3% at 1300 C after pyrolysis.")
    assert quote_in_pdf("initial coulombic efficiency reached 82.3%", pdf)


def test_quote_match_survives_spacing_and_punctuation():
    # PDFs drop spaces, hyphenate across line breaks, and swap minus signs;
    # normalisation (alphanumeric only) should bridge all of that.
    pdf = _norm("re-\nversible  capacity   of 312 mAh g-1")
    assert quote_in_pdf("reversible capacity of 312 mAh g−1", pdf)


def test_quote_missing_when_absent():
    pdf = _norm("This paper reports a glucose-derived carbon and its rate capability.")
    assert not quote_in_pdf("the plateau capacity was 180 mAh per gram at 1500 C", pdf)


def test_key_number_matches_float_after_dot_strip():
    # _norm strips the decimal point, so 306.4 must be matched as the run "3064".
    pdf = _norm("Table 2 lists 306.4 and 64.7 mAh/g for this sample.")
    assert _key_number_in_pdf({"reversible_capacity_mAhg": 306.4}, pdf)


def test_key_number_absent_is_rejected():
    pdf = _norm("No relevant figures of merit are tabulated in the text.")
    assert not _key_number_in_pdf({"reversible_capacity_mAhg": 306.4, "ice_pct": None}, pdf)


def test_key_number_ignores_two_digit_values():
    # a 2-digit value matches too easily by chance; the check needs >= 3 digits.
    pdf = _norm("the value 12 and the year 1990 appear here")
    assert not _key_number_in_pdf({"ice_pct": 12.0}, pdf)


def test_whole_number_float_keeps_all_digits():
    # 340.0 must become "340", not "34" (a naive rstrip('0') bug).
    pdf = _norm("a reported capacity of 340 mAh/g")
    assert _key_number_in_pdf({"reversible_capacity_mAhg": 340.0}, pdf)
    assert not _key_number_in_pdf({"reversible_capacity_mAhg": 340.0}, _norm("only 34 here"))
