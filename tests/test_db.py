from db.session import (
    add_chat_message,
    create_reminder,
    delete_all_data,
    delete_medicine,
    get_chat_history,
    get_settings,
    list_medicines,
    list_reminders,
    save_medicine,
    update_settings,
)


def test_database_crud_and_delete_all(tmp_path):
    db_url = f"sqlite:///{(tmp_path / 'test_mediscan.db').as_posix()}"

    med = save_medicine(
        brand_name="Dolo 650",
        generic_name="Paracetamol",
        strength="650 mg",
        dosage_form="tablet",
        manufacturer="Micro Labs",
        batch_number="B123",
        manufacturing_date="2025-08",
        expiry_date="2027-08",
        storage_instructions="Store below 30C",
        db_url=db_url,
    )
    assert med.id is not None

    found = list_medicines(search_query="Dolo", db_url=db_url)
    assert len(found) == 1
    assert found[0].generic_name == "Paracetamol"

    create_reminder(
        medicine_id=med.id,
        reminder_type="dose",
        time_str="08:00 AM",
        db_url=db_url,
    )
    assert len(list_reminders(db_url=db_url)) == 1

    add_chat_message(med.id, "user", "What is this for?", db_url=db_url)
    assert len(get_chat_history(med.id, db_url=db_url)) == 1

    update_settings(language="Telugu", acknowledge_disclaimer=True, db_url=db_url)
    assert get_settings(db_url=db_url).language == "Telugu"

    assert delete_medicine(med.id, db_url=db_url) is True
    assert list_medicines(db_url=db_url) == []

    # Re-add and verify delete_all_data wipes everything
    save_medicine(
        brand_name="Brufen",
        generic_name="Ibuprofen",
        strength="400 mg",
        dosage_form="tablet",
        manufacturer=None,
        batch_number=None,
        manufacturing_date=None,
        expiry_date="2027-01",
        storage_instructions=None,
        db_url=db_url,
    )
    delete_all_data(db_url=db_url)
    assert list_medicines(db_url=db_url) == []
