import importlib
import sys
from types import ModuleType, SimpleNamespace

import pytest


class ValidationError(Exception):
	pass


class Doc(dict):
	__getattr__ = dict.get


def load_mailbox(monkeypatch, departments=None, employees=None, users=()):
	fake_frappe = ModuleType("frappe")
	fake_frappe._ = lambda text: text
	fake_frappe._dict = Doc
	fake_frappe.ValidationError = ValidationError
	fake_frappe.whitelist = lambda *args, **kwargs: lambda fn: fn
	fake_frappe.PermissionError = type("PermissionError", (Exception,), {})

	def throw(message, exc=ValidationError):
		raise exc(message)

	fake_frappe.throw = throw
	fake_frappe.get_cached_value = lambda doctype, name, field: (departments or {}).get(name)
	fake_frappe.db = SimpleNamespace(
		get_value=lambda doctype, name, fields, as_dict=False: (employees or {}).get(name),
		exists=lambda doctype, name: name in users,
	)
	monkeypatch.setitem(sys.modules, "frappe", fake_frappe)
	monkeypatch.setitem(sys.modules, "requests", ModuleType("requests"))

	import reyal_core.mailbox as mailbox

	return importlib.reload(mailbox)


SETTINGS = Doc(domain="company.example", fallback="info@company.example")


@pytest.mark.parametrize(
	("full_name", "local"),
	[
		("John  Kamau Roe", "john.r"),
		("Mary Wairimu Smith", "mary.s"),
		("Grace Akinyi O.", "grace.o"),
		("Peter Nzūki Kamau", "peter.k"),
		("Madonna", "madonna"),
		("  ", ""),
	],
)
def test_address_is_first_name_and_last_initial(monkeypatch, full_name, local):
	assert load_mailbox(monkeypatch).suggest_local_part(full_name) == local


def test_address_must_be_on_the_mail_domain(monkeypatch):
	mailbox = load_mailbox(monkeypatch)

	assert mailbox.split_address(" Jane.D@Company.example ", "company.example") == "jane.d"
	for bad in (
		"jane.d@personal.example",
		"jane d@company.example",
		".jane@company.example",
		"@company.example",
		"jane.d",
	):
		with pytest.raises(ValidationError):
			mailbox.split_address(bad, "company.example")


def employee(**changes):
	return Doc(
		{
			"status": "Active",
			"user_id": None,
			"company_email": None,
			"department": "Front Desk - AC",
			**changes,
		}
	)


def test_button_shows_for_an_active_employee_in_a_mail_department(monkeypatch):
	mailbox = load_mailbox(monkeypatch, departments={"Front Desk - AC": 1, "Kitchen - AC": 0})

	assert mailbox.can_create(employee(), SETTINGS)


@pytest.mark.parametrize(
	"change",
	[
		{"status": "Left"},
		{"user_id": "jdoe@login.example"},
		{"company_email": "jane.d@company.example"},
		{"department": "Kitchen - AC"},
		{"department": None},
	],
)
def test_button_is_hidden_otherwise(monkeypatch, change):
	mailbox = load_mailbox(monkeypatch, departments={"Front Desk - AC": 1, "Kitchen - AC": 0})

	assert not mailbox.can_create(employee(**change), SETTINGS)


def test_button_is_hidden_when_mailboxes_are_off(monkeypatch):
	mailbox = load_mailbox(monkeypatch, departments={"Front Desk - AC": 1})

	assert not mailbox.can_create(employee(), None)


def test_leaver_mail_goes_to_the_manager(monkeypatch):
	mailbox = load_mailbox(
		monkeypatch,
		employees={"EMP-1": Doc(company_email="Mary.S@company.example", user_id="mary.s@company.example")},
	)

	assert mailbox.forward_address(Doc(reports_to="EMP-1"), SETTINGS) == "mary.s@company.example"


def test_manager_login_counts_when_company_email_is_blank(monkeypatch):
	mailbox = load_mailbox(
		monkeypatch, employees={"EMP-1": Doc(company_email=None, user_id="john.r@company.example")}
	)

	assert mailbox.forward_address(Doc(reports_to="EMP-1"), SETTINGS) == "john.r@company.example"


@pytest.mark.parametrize(
	("reports_to", "employees"),
	[(None, {}), ("EMP-1", {"EMP-1": Doc(company_email="boss@personal.example", user_id=None)})],
)
def test_leaver_mail_falls_back_without_a_company_manager(monkeypatch, reports_to, employees):
	mailbox = load_mailbox(monkeypatch, employees=employees)

	assert mailbox.forward_address(Doc(reports_to=reports_to), SETTINGS) == "info@company.example"


def test_close_needs_a_manager_or_fallback(monkeypatch):
	mailbox = load_mailbox(monkeypatch)

	with pytest.raises(ValidationError):
		mailbox.forward_address(Doc(reports_to=None), Doc(domain="company.example", fallback=""))


def ours(target, allow_mfa_reset=False):
	return {
		"type": "email",
		"target": target,
		"description": "Personal email",
		"allowMfaReset": allow_mfa_reset,
	}


@pytest.mark.parametrize(
	("methods", "personal_email", "expected"),
	[
		([], "jane@personal.example", ("save", None)),
		([ours("old@personal.example")], "Jane@Personal.example ", ("save", "old@personal.example")),
		([ours("jane@personal.example")], "jane@personal.example", ("keep", "jane@personal.example")),
		(
			[ours("jane@personal.example", allow_mfa_reset=True)],
			"jane@personal.example",
			("save", "jane@personal.example"),
		),
		([ours("jane@personal.example")], "", ("remove", "jane@personal.example")),
		([], None, ("keep", None)),
		([ours("jane@personal.example")], "jane.d@company.example", ("skip", "jane@personal.example")),
	],
)
def test_recovery_method_follows_the_personal_email(monkeypatch, methods, personal_email, expected):
	mailbox = load_mailbox(monkeypatch)

	assert mailbox.recovery_change(methods, personal_email, "company.example") == expected


def test_reset_methods_the_user_added_are_left_alone(monkeypatch):
	mailbox = load_mailbox(monkeypatch)
	theirs = {
		"type": "email",
		"target": "jane@backup.example",
		"description": "Backup",
		"allowMfaReset": True,
	}

	assert mailbox.recovery_change([theirs], "", "company.example") == ("keep", None)
	assert mailbox.recovery_change([theirs], "jane@personal.example", "company.example") == ("save", None)


def saved_employee(changed, **values):
	defaults = {
		"name": "EMP-9",
		"company_email": "jane.d@company.example",
		"personal_email": "jane@personal.example",
	}
	doc = employee(**{**defaults, **values})
	doc.has_value_changed = lambda field: field in changed
	return doc


@pytest.mark.parametrize(
	("changed", "values", "queued"),
	[
		({"personal_email"}, {}, True),
		({"department"}, {}, False),
		({"personal_email"}, {"status": "Left"}, False),
		({"personal_email"}, {"company_email": "jane@personal.example"}, False),
	],
)
def test_personal_email_change_queues_the_sync(monkeypatch, changed, values, queued):
	mailbox = load_mailbox(monkeypatch)
	jobs = []
	monkeypatch.setattr(mailbox, "get_settings", lambda: SETTINGS)
	monkeypatch.setattr(
		mailbox.frappe, "enqueue", lambda method, **kwargs: jobs.append(kwargs), raising=False
	)

	mailbox.sync_recovery_email(saved_employee(changed, **values))

	assert jobs == ([{"employee": "EMP-9", "enqueue_after_commit": True}] if queued else [])


def test_closing_a_mailbox_removes_its_reset_methods(monkeypatch):
	mailbox = load_mailbox(monkeypatch)
	calls = []
	leaver = employee(
		name="EMP-9", status="Left", company_email="jane.d@company.example", personal_email=None
	)
	leaver.add_comment = lambda *args: None
	monkeypatch.setattr(mailbox, "get_settings", lambda: SETTINGS)
	monkeypatch.setattr(mailbox.frappe, "get_doc", lambda doctype, name: leaver, raising=False)
	monkeypatch.setattr(mailbox, "forward_address", lambda doc, settings: "mary.s@company.example")

	def purelymail(method, payload):
		calls.append((method, payload.get("target")))
		if method == "listPasswordReset":
			return {
				"users": [
					ours("jane@personal.example"),
					{"target": "jane@backup.example", "description": "Backup"},
				]
			}
		return {"rules": []} if method == "listRoutingRules" else {}

	monkeypatch.setattr(mailbox, "purelymail", purelymail)

	mailbox.close_mailbox("EMP-9")

	assert ("deletePasswordReset", "jane@personal.example") in calls
	assert ("deletePasswordReset", "jane@backup.example") in calls
	assert calls.index(("modifyUser", None)) < calls.index(("deletePasswordReset", "jane@personal.example"))


@pytest.mark.parametrize(
	("methods", "personal_email", "expected_calls"),
	[
		(
			[ours("old@personal.example")],
			"jane@personal.example",
			[
				("upsertPasswordReset", "jane@personal.example", None),
				("deletePasswordReset", "old@personal.example", None),
			],
		),
		(
			[ours("jane@personal.example", allow_mfa_reset=True)],
			"jane@personal.example",
			[("upsertPasswordReset", "jane@personal.example", "jane@personal.example")],
		),
		([], "jane@personal.example", [("upsertPasswordReset", "jane@personal.example", None)]),
	],
)
def test_a_new_address_is_added_before_the_old_one_is_removed(
	monkeypatch, methods, personal_email, expected_calls
):
	mailbox = load_mailbox(monkeypatch)
	calls = []
	doc = employee(name="EMP-9", company_email="jane.d@company.example", personal_email=personal_email)
	doc.add_comment = lambda *args: None
	monkeypatch.setattr(mailbox, "get_settings", lambda: SETTINGS)
	monkeypatch.setattr(mailbox.frappe, "get_doc", lambda doctype, name: doc, raising=False)

	def purelymail(method, payload):
		if method == "listPasswordReset":
			return {"users": methods}
		calls.append((method, payload.get("target"), payload.get("existingTarget")))
		return {}

	monkeypatch.setattr(mailbox, "purelymail", purelymail)

	mailbox.set_recovery_email("EMP-9")

	assert calls == expected_calls
