import pytest
from conftest import ValidationError

STAFF_DOCTYPES = ("Employee Promotion", "Employee Transfer")


def test_promotion_date_sets_the_year_and_month(load_with_fake_frappe):
	staff, _ = load_with_fake_frappe("reyal_core.staff", STAFF_DOCTYPES)
	promotion = {"promotion_date": "2025-10-01"}

	assert (staff.promotion_year(promotion, "PROMYY"), staff.promotion_month(promotion, "PROMMM")) == (
		"25",
		"10",
	)


def test_transfer_date_sets_the_year_and_month(load_with_fake_frappe):
	staff, _ = load_with_fake_frappe("reyal_core.staff", STAFF_DOCTYPES)
	transfer = {"transfer_date": "2026-12-15"}

	assert (staff.transfer_year(transfer), staff.transfer_month(transfer)) == ("26", "12")


@pytest.mark.parametrize(
	("variable", "doc"),
	[("promotion_year", None), ("promotion_month", {}), ("transfer_year", {"transfer_date": None})],
)
def test_naming_date_is_required(load_with_fake_frappe, variable, doc):
	staff, _ = load_with_fake_frappe("reyal_core.staff", STAFF_DOCTYPES)

	with pytest.raises(ValidationError):
		getattr(staff, variable)(doc)


def test_staff_naming_is_created_and_owned_by_reyal(load_with_fake_frappe):
	staff, calls = load_with_fake_frappe("reyal_core.staff", STAFF_DOCTYPES)
	staff.set_staff_naming()

	assert [call[1][:4] for call in calls if call[0] == "make"] == [
		("Employee Promotion", None, "autoname", "SPR-.PROMYY.PROMMM.#"),
		("Employee Transfer", None, "autoname", "STR-.TRFYY.TRFMM.#"),
	]
	assert [call for call in calls if call[0] == "set_value"] == [
		(
			"set_value",
			"Employee Promotion-main-autoname",
			{"value": "SPR-.PROMYY.PROMMM.#", "module": "Reyal"},
		),
		("set_value", "Employee Transfer-main-autoname", {"value": "STR-.TRFYY.TRFMM.#", "module": "Reyal"}),
	]


def test_staff_naming_is_skipped_without_hrms(load_with_fake_frappe):
	staff, calls = load_with_fake_frappe("reyal_core.staff")
	staff.set_staff_naming()

	assert calls == []
