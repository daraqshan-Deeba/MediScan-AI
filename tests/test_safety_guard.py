from agents.safety_guard import check_emergency_intent, run_safety_guard


def test_emergency_phrases_trigger_immediate_stop():
    for phrase in [
        "I accidentally took an overdose of 10 tablets",
        "My child has trouble breathing and swelling of lips",
        "I swallowed too much syrup, what do I do?",
    ]:
        assert check_emergency_intent(phrase) is True
        res = run_safety_guard("Some draft", user_query=phrase)
        assert res.emergency_detected is True
        assert "emergency" in res.final_text.lower()


def test_safety_guard_blocks_personal_dosing_and_diagnosis():
    unsafe_draft = "You have a bacterial infection. You should take 2 tablets every 6 hours."
    res = run_safety_guard(unsafe_draft, language="English", is_expired=True)
    assert res.is_safe is False
    assert len(res.violations) >= 1
    assert "expired" in res.final_text.lower()
    assert "doctor" in res.final_text.lower()
    assert "you should take 2 tablets" not in res.final_text.lower()
