from datetime import date

from tools.expiry import check_expiry, parse_month_year


def test_parse_month_year_formats():
    assert parse_month_year("2027-08") == date(2027, 8, 31)
    assert parse_month_year("08/2027") == date(2027, 8, 31)
    assert parse_month_year("EXP 08-27") == date(2027, 8, 31)
    assert parse_month_year("AUG 2027") == date(2027, 8, 31)
    assert parse_month_year("2026-02") == date(2026, 2, 28)
    assert parse_month_year(None) is None
    assert parse_month_year("Not visible on label") is None


def test_check_expiry_statuses():
    ref = date(2026, 12, 7)

    expired = check_expiry("2026-10", reference_date=ref)
    assert expired.status == "Expired"
    assert expired.badge_color == "red"

    soon = check_expiry("2026-12", reference_date=ref)
    assert soon.status == "Expiring within 30 days"
    assert soon.badge_color == "amber"

    valid = check_expiry("2027-08", reference_date=ref)
    assert valid.status == "Valid"
    assert valid.badge_color == "green"

    unknown = check_expiry(None, reference_date=ref)
    assert unknown.status == "Unknown"
    assert unknown.badge_color == "grey"
