from app.gst.gstin import checksum_char, parse_gstin
from app.gst.permissions import Permission, Role, has_permission
from app.gst.rules import active_rule


def test_known_gstin_checksum():
    parsed = parse_gstin("27aapfu0939f1zv")
    assert parsed.ok
    assert parsed.gstin == "27AAPFU0939F1ZV"
    assert parsed.state_code == "27"
    assert parsed.state_name == "Maharashtra"
    assert parsed.pan == "AAPFU0939F"
    assert checksum_char("27AAPFU0939F1Z") == "V"


def test_checksum_rejects_a_changed_character():
    parsed = parse_gstin("27AAPFU0939F1ZX")
    assert not parsed.checksum_valid
    assert parsed.problems


def test_unknown_state_code_is_rejected():
    body = "00AAAAA0000A1Z"
    parsed = parse_gstin(body + checksum_char(body))
    assert not parsed.format_valid


def test_read_only_cannot_write_companies():
    assert not has_permission(Role.READ_ONLY, Permission.COMPANY_WRITE)
    assert has_permission(Role.COMPANY_ADMIN, Permission.COMPANY_WRITE)
    assert not has_permission(Role.CA_ACCOUNTANT, Permission.USER_MANAGE)
    assert has_permission(Role.CA_FIRM_ADMIN, Permission.ASSIGNMENT_MANAGE)


def test_rules_fail_closed_when_nothing_is_verified(db):
    from datetime import date

    assert active_rule(db, "tax_rates", date(2026, 12, 7)) is None
