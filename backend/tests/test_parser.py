import pytest

from app.services.extraction.numbers import parse_number
from app.services.extraction.parser import parse_order_text


def simple(text):
    return [(l.quantity, l.unit, l.product_phrase) for l in parse_order_text(text)]


@pytest.mark.parametrize(
    ("token", "value"),
    [("2", 2), ("1.5", 1.5), ("1/2", 0.5), ("do", 2), ("paanch", 5), ("پانچ", 5),
     ("derh", 1.5), ("dhai", 2.5), ("aadha", 0.5), ("cheeni", None)],
)
def test_parse_number(token, value):
    assert parse_number(token) == value


def test_blueprint_example():
    assert simple("2 cartons oil aur 1 tura cheeni") == [(2, "carton", "oil"), (1, "tura", "cheeni")]


def test_roman_urdu_list_with_commas_and_aur():
    assert simple("2 ture cheeni, 5 kg aata aur 1 darjan anday") == [
        (2, "tura", "cheeni"), (5, "kg", "aata"), (1, "darjan", "anday")]


def test_urdu_script_and_urdu_digits():
    assert simple("۲ توڑے چینی اور پانچ کلو آٹا") == [(2, "tura", "چینی"), (5, "kg", "آٹا")]


def test_numbered_lines_and_number_words():
    text = "1) do bori atta\n2) teen peti oil\n- ek pao haldi"
    assert simple(text) == [(2, "bori", "atta"), (3, "peti", "oil"), (1, "pao", "haldi")]


def test_two_orders_without_separator():
    assert simple("2 kg cheeni 3 kg chawal") == [(2, "kg", "cheeni"), (3, "kg", "chawal")]
    assert simple("cheeni 2 kg chawal 3 kg") == [(2, "kg", "cheeni"), (3, "kg", "chawal")]


def test_glued_unit_and_filler_words_removed():
    assert simple("5kg besan chahiye") == [(5, "kg", "besan")]
    assert simple("cheeni 2 kilo bhej do") == [(2, "kg", "cheeni")]


def test_mixed_fraction_and_decimal():
    assert simple("daal masoor 2.5 kg plus 1 1/2 kg moong") == [
        (2.5, "kg", "daal masoor"), (1.5, "kg", "moong")]


def test_missing_quantity_is_not_invented():
    assert simple("ghee") == [(None, None, "ghee")]


def test_raw_phrase_is_kept():
    line = parse_order_text("2 Ture Cheeni")[0]
    assert line.raw_phrase == "2 ture cheeni"
    assert line.unit_raw == "ture"


def test_price_becomes_variant_not_a_second_line():
    lines = parse_order_text("5 box super cake 20 rupees waly")
    assert len(lines) == 1
    assert (lines[0].quantity, lines[0].unit, lines[0].product_phrase) == (5, "box", "super cake")
    assert lines[0].variant == "Rs 20 pack"


def test_photo_sample_lists():
    assert simple("2 bags sugar\n4 box biscuits") == [(2, "bori", "sugar"), (4, "box", "biscuits")]
    assert simple("Teen carton oil do cartoon biscuits. Panch cartoon garam masala ka.") == [
        (3, "carton", "oil"), (2, "carton", "biscuits"), (5, "carton", "garam masala")]
    urdu = "آج کا سامان\n• آئل ٦ کارٹن\n• چینی 2 بوریاں\n• آٹا 20 کلو"
    assert simple(urdu) == [(6, "carton", "آئل"), (2, "bori", "چینی"), (20, "kg", "آٹا")]


def test_wrapped_line_is_joined():
    assert simple("do carton\nbiscuits") == [(2, "carton", "biscuits")]


def test_speech_spellings():
    # Whisper writes Urdu words in different ways; sound-alike letters are accepted
    assert simple("بھائی ٹین پیٹی کوکنگ آئل") == [(3, "peti", "کوکنگ آئل")]
    assert simple("پاچ پیکٹ گرم مسالحہ") == [(5, "packet", "گرم مسالحہ")]
    assert simple("دھائی کلو بیسن") == [(2.5, "kg", "بیسن")]
    assert simple("بیس کلو بیسن") == [(20, "kg", "بیسن")]  # besan is not a number
    assert simple("Please send 10 kg rice to dozen eggs") == [(10, "kg", "rice"), (2, "darjan", "eggs")]
