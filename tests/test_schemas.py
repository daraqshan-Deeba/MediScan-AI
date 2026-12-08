from schemas.label import MedicineLabel


def test_medicine_label_normalization_and_null_handling():
    label = MedicineLabel(
        brand_name="Dolo 650",
        generic_name="Paracetamol",
        strength="650 mg",
        dosage_form="Tablets",
        manufacturer="Not visible on label",
        expiry_date="2027-08",
        printed_warnings="Keep out of reach of children.",
        legibility="good",
    )
    assert label.dosage_form == "tablet"
    assert label.manufacturer is None
    assert label.printed_warnings == ["Keep out of reach of children."]
    assert label.batch_number is None
