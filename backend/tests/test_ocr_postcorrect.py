from app.services.ocr.postcorrect import build_vocabulary, correct_text

VOCAB = build_vocabulary(
    ["cheeni", "kaly chaany", "white chaany", "patti", "pani", "kausar oil", "kausar ghee",
     "biscuit", "super biscuit", "oil", "sugar"],
    priority=["kilo", "tura", "peti", "darjan", "box", "carton", "bori", "teen", "do", "panch"],
)


def test_handwritten_digits_at_line_start():
    assert correct_text("a kilo cheeni", VOCAB) == "2 kilo cheeni"
    assert correct_text("α peh kausas oil", VOCAB) == "2 peti kausar oil"
    assert correct_text("lo box biscuit", VOCAB) == "10 box biscuit"
    assert correct_text("u box biscuit", VOCAB) == "4 box biscuit"


def test_glued_words_are_split():
    assert correct_text("akilocheeni", VOCAB) == "2 kilo cheeni"


def test_handwriting_letter_confusions():
    assert correct_text("3 Tuso kaly chaany", VOCAB) == "3 tura kaly chaany"
    assert correct_text("3 Caoton oil", VOCAB) == "3 carton oil"


def test_no_risky_guess_for_short_words():
    # 'pai' could be patti or pani: leave it for the user instead of guessing wrong
    assert correct_text("2 darjan pai", VOCAB) == "2 darjan pai"


def test_urdu_lines_untouched_and_dashes_removed():
    assert correct_text("چینی 2 بوریاں", VOCAB) == "چینی 2 بوریاں"
    assert correct_text("10 box-super biscuit", VOCAB) == "10 box super biscuit"


def test_urdu_spelling_repair_fixes_one_letter_and_glued_words():
    vocab = build_vocabulary(["دال مسور", "درجن", "کلو", "عدد", "صابن"], priority=["پندرہ", "دو", "کلو", "درجن", "عدد"])
    assert correct_text("پندہ کلو دال مسود", vocab) == "پندرہ کلو دال مسور"  # lost / wrong letter
    assert correct_text("دودرجن صابن", vocab) == "دو درجن صابن"  # two words glued
    assert correct_text("3کلو صابن", vocab) == "3 کلو صابن"  # number glued to the unit


def test_urdu_spelling_repair_leaves_unknown_words_alone():
    vocab = build_vocabulary(["چینی", "ایک"], priority=["ایک"])
    assert correct_text("2 پیکٹ سرف ایکس", vocab) == "2 پیکٹ سرف ایکس"  # 'ایکس' must not become 'ایک'
