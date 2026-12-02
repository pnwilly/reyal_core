def test_reason_is_asked_for_only_when_the_purpose_is_other(load_with_fake_frappe):
	loans, calls = load_with_fake_frappe("reyal_core.loans", ("Loan Application",))
	loans.set_loan_purpose_reason()

	fields = next(call[1] for call in calls if call[0] == "custom_fields")
	reason = fields["Loan Application"][0]
	assert reason["fieldname"] == "description"
	assert reason["depends_on"] == reason["mandatory_depends_on"] == "eval:doc.loan_purpose=='Other'"
	assert reason["allow_on_submit"] == 1


def test_loan_purpose_can_be_set_after_submit(load_with_fake_frappe):
	loans, calls = load_with_fake_frappe("reyal_core.loans", ("Loan Application",))
	loans.set_loan_purpose_reason()

	assert [call[1][:4] for call in calls if call[0] == "make"] == [
		("Loan Application", "loan_purpose", "allow_on_submit", "1")
	]
	assert ("clear_cache", "Loan Application") in calls


def test_reason_is_skipped_without_lending(load_with_fake_frappe):
	loans, calls = load_with_fake_frappe("reyal_core.loans")
	loans.set_loan_purpose_reason()

	assert calls == []
