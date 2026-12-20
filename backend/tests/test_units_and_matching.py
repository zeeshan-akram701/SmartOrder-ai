import uuid

from app.services.units.converter import Rule, convert

SUGAR, FLOUR, OIL = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
RULES = [
    Rule("tura", "kg", 50, "category", scope_category="sugar"),
    Rule("tura", "kg", 50, "category", scope_category="rice"),
    Rule("bori", "kg", 50, "global"),
    Rule("darjan", "piece", 12, "global"),
    Rule("peti", "packet", 12, "product", product_id=OIL),
]
BASE = {"kg", "litre", "piece"}


def test_tura_of_sugar_is_50_kg_per_tura():
    c = convert(2, "tura", SUGAR, "sugar", RULES, BASE)
    assert (c.quantity, c.unit) == (100, "kg")


def test_tura_rule_does_not_apply_to_flour():
    c = convert(2, "tura", FLOUR, "flour", RULES, BASE)
    assert c.quantity is None and c.unit is None
    assert c.missing_rule is True


def test_bori_and_darjan_are_global():
    assert convert(3, "bori", FLOUR, "flour", RULES, BASE).quantity == 150
    assert convert(2, "darjan", None, None, RULES, BASE).quantity == 24


def test_peti_is_per_product():
    assert convert(2, "peti", OIL, "oil", RULES, BASE).quantity == 24
    assert convert(2, "peti", FLOUR, "flour", RULES, BASE).missing_rule is True


def test_product_rule_beats_global_rule():
    rules = RULES + [Rule("bori", "kg", 40, "product", product_id=FLOUR)]
    assert convert(1, "bori", FLOUR, "flour", rules, BASE).quantity == 40


def test_base_unit_kept():
    c = convert(5, "kg", FLOUR, "flour", RULES, BASE)
    assert (c.quantity, c.unit, c.rule) == (5, "kg", None)



def test_matcher_with_seed(db_session):
    from app.repositories.catalogue import load_entries
    from app.services.matching.matcher import CatalogueMatcher

    m = CatalogueMatcher(load_entries(db_session))
    assert m.match("cheeni").product.sku == "SUG-001"
    assert m.match("چینی").product.sku == "SUG-001"
    assert m.match("cheni").product.sku == "SUG-001"  # typo
    assert m.match("aata").product.sku == "FLR-001"
    assert m.match("anday").product.sku == "EGG-001"
    # Vague words must NOT be guessed
    assert m.match("sabun").status == "ambiguous"
    assert m.match("chawal").status == "ambiguous"
    assert m.match("xyz bread").status == "unmatched"
