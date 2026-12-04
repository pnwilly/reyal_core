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


SETTINGS = Doc(domain="reyal.email", fallback="info@reyal.email")


@pytest.mark.parametrize(
	("full_name", "local"),
	[
		("Brian  Williams Adeya", "brian.a"),
		("Hillary Wenani Nyongesa", "hillary.n"),
		("Lilian Achieng O.", "lilian.o"),
		("Vincent Nzūla Katiku", "vincent.k"),
		("Madonna", "madonna"),
		("  ", ""),
	],
)
def test_address_is_first_name_and_last_initial(monkeypatch, full_name, local):
	assert load_mailbox(monkeypatch).suggest_local_part(full_name) == local


def test_address_must_be_on_the_mail_domain(monkeypatch):
	mailbox = load_mailbox(monkeypatch)

	assert mailbox.split_address(" Jane.D@Reyal.email ", "reyal.email") == "jane.d"
	for bad in ("jane.d@gmail.com", "jane d@reyal.email", ".jane@reyal.email", "@reyal.email", "jane.d"):
		with pytest.raises(ValidationError):
			mailbox.split_address(bad, "reyal.email")


def employee(**changes):
	return Doc(
		{
			"status": "Active",
			"user_id": None,
			"company_email": None,
			"department": "Front Office - HC",
			**changes,
		}
	)


def test_button_shows_for_an_active_employee_in_a_mail_department(monkeypatch):
	mailbox = load_mailbox(monkeypatch, departments={"Front Office - HC": 1, "Kitchen - HC": 0})

	assert mailbox.can_create(employee(), SETTINGS)


@pytest.mark.parametrize(
	"change",
	[
		{"status": "Left"},
		{"user_id": "614@hi2.in"},
		{"company_email": "jane.d@reyal.email"},
		{"department": "Kitchen - HC"},
		{"department": None},
	],
)
def test_button_is_hidden_otherwise(monkeypatch, change):
	mailbox = load_mailbox(monkeypatch, departments={"Front Office - HC": 1, "Kitchen - HC": 0})

	assert not mailbox.can_create(employee(**change), SETTINGS)


def test_button_is_hidden_when_mailboxes_are_off(monkeypatch):
	mailbox = load_mailbox(monkeypatch, departments={"Front Office - HC": 1})

	assert not mailbox.can_create(employee(), None)


def test_leaver_mail_goes_to_the_manager(monkeypatch):
	mailbox = load_mailbox(
		monkeypatch,
		employees={"HC-1": Doc(company_email="Phylis.M@reyal.email", user_id="phylis.m@reyal.email")},
	)

	assert mailbox.forward_address(Doc(reports_to="HC-1"), SETTINGS) == "phylis.m@reyal.email"


def test_manager_login_counts_when_company_email_is_blank(monkeypatch):
	mailbox = load_mailbox(
		monkeypatch, employees={"HC-1": Doc(company_email=None, user_id="hillary.n@reyal.email")}
	)

	assert mailbox.forward_address(Doc(reports_to="HC-1"), SETTINGS) == "hillary.n@reyal.email"


@pytest.mark.parametrize(
	("reports_to", "employees"),
	[(None, {}), ("HC-1", {"HC-1": Doc(company_email="boss@gmail.com", user_id=None)})],
)
def test_leaver_mail_falls_back_without_a_company_manager(monkeypatch, reports_to, employees):
	mailbox = load_mailbox(monkeypatch, employees=employees)

	assert mailbox.forward_address(Doc(reports_to=reports_to), SETTINGS) == "info@reyal.email"


def test_close_needs_a_manager_or_fallback(monkeypatch):
	mailbox = load_mailbox(monkeypatch)

	with pytest.raises(ValidationError):
		mailbox.forward_address(Doc(reports_to=None), Doc(domain="reyal.email", fallback=""))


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
		([], "jane@gmail.com", ("save", None)),
		([ours("old@gmail.com")], "Jane@Gmail.com ", ("save", "old@gmail.com")),
		([ours("jane@gmail.com")], "jane@gmail.com", ("keep", "jane@gmail.com")),
		([ours("jane@gmail.com", allow_mfa_reset=True)], "jane@gmail.com", ("save", "jane@gmail.com")),
		([ours("jane@gmail.com")], "", ("remove", "jane@gmail.com")),
		([], None, ("keep", None)),
		([ours("jane@gmail.com")], "jane.d@reyal.email", ("skip", "jane@gmail.com")),
	],
)
def test_recovery_method_follows_the_personal_email(monkeypatch, methods, personal_email, expected):
	mailbox = load_mailbox(monkeypatch)

	assert mailbox.recovery_change(methods, personal_email, "reyal.email") == expected


def test_reset_methods_the_user_added_are_left_alone(monkeypatch):
	mailbox = load_mailbox(monkeypatch)
	theirs = {"type": "email", "target": "jane@yahoo.com", "description": "Backup", "allowMfaReset": True}

	assert mailbox.recovery_change([theirs], "", "reyal.email") == ("keep", None)
	assert mailbox.recovery_change([theirs], "jane@gmail.com", "reyal.email") == ("save", None)


def saved_employee(changed, **values):
	defaults = {"name": "HC-9", "company_email": "jane.d@reyal.email", "personal_email": "jane@gmail.com"}
	doc = employee(**{**defaults, **values})
	doc.has_value_changed = lambda field: field in changed
	return doc


@pytest.mark.parametrize(
	("changed", "values", "queued"),
	[
		({"personal_email"}, {}, True),
		({"department"}, {}, False),
		({"personal_email"}, {"status": "Left"}, False),
		({"personal_email"}, {"company_email": "jane@gmail.com"}, False),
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

	assert jobs == ([{"employee": "HC-9", "enqueue_after_commit": True}] if queued else [])


def test_closing_a_mailbox_removes_its_reset_methods(monkeypatch):
	mailbox = load_mailbox(monkeypatch)
	calls = []
	leaver = employee(name="HC-9", status="Left", company_email="jane.d@reyal.email", personal_email=None)
	leaver.add_comment = lambda *args: None
	monkeypatch.setattr(mailbox, "get_settings", lambda: SETTINGS)
	monkeypatch.setattr(mailbox.frappe, "get_doc", lambda doctype, name: leaver, raising=False)
	monkeypatch.setattr(mailbox, "forward_address", lambda doc, settings: "phylis.m@reyal.email")

	def purelymail(method, payload):
		calls.append((method, payload.get("target")))
		if method == "listPasswordReset":
			return {"users": [ours("jane@gmail.com"), {"target": "jane@yahoo.com", "description": "Backup"}]}
		return {"rules": []} if method == "listRoutingRules" else {}

	monkeypatch.setattr(mailbox, "purelymail", purelymail)

	mailbox.close_mailbox("HC-9")

	assert ("deletePasswordReset", "jane@gmail.com") in calls
	assert ("deletePasswordReset", "jane@yahoo.com") in calls
	assert calls.index(("modifyUser", None)) < calls.index(("deletePasswordReset", "jane@gmail.com"))


@pytest.mark.parametrize(
	("methods", "personal_email", "expected_calls"),
	[
		(
			[ours("old@gmail.com")],
			"jane@gmail.com",
			[("upsertPasswordReset", "jane@gmail.com", None), ("deletePasswordReset", "old@gmail.com", None)],
		),
		(
			[ours("jane@gmail.com", allow_mfa_reset=True)],
			"jane@gmail.com",
			[("upsertPasswordReset", "jane@gmail.com", "jane@gmail.com")],
		),
		([], "jane@gmail.com", [("upsertPasswordReset", "jane@gmail.com", None)]),
	],
)
def test_a_new_address_is_added_before_the_old_one_is_removed(
	monkeypatch, methods, personal_email, expected_calls
):
	mailbox = load_mailbox(monkeypatch)
	calls = []
	doc = employee(name="HC-9", company_email="jane.d@reyal.email", personal_email=personal_email)
	doc.add_comment = lambda *args: None
	monkeypatch.setattr(mailbox, "get_settings", lambda: SETTINGS)
	monkeypatch.setattr(mailbox.frappe, "get_doc", lambda doctype, name: doc, raising=False)

	def purelymail(method, payload):
		if method == "listPasswordReset":
			return {"users": methods}
		calls.append((method, payload.get("target"), payload.get("existingTarget")))
		return {}

	monkeypatch.setattr(mailbox, "purelymail", purelymail)

	mailbox.set_recovery_email("HC-9")

	assert calls == expected_calls
