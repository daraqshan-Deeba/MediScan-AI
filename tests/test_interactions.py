from tools.interactions import check_interactions


def test_interactions_detects_paracetamol_duplicate_and_nsaid_pair():
    meds = [
        {"brand_name": "Dolo 650", "generic_name": "Paracetamol"},
        {"brand_name": "Crocin", "generic_name": "Acetaminophen 500 mg"},
        {"brand_name": "Brufen", "generic_name": "Ibuprofen"},
        {"brand_name": "Ecosprin", "generic_name": "Aspirin"},
    ]
    warnings = check_interactions(meds)
    assert len(warnings) >= 2
    pairs = {(w.ingredient_a.lower(), w.ingredient_b.lower()) for w in warnings}
    assert ("paracetamol", "paracetamol") in pairs
    assert ("ibuprofen", "aspirin") in pairs or ("aspirin", "ibuprofen") in pairs
