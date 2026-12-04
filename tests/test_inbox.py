import importlib
import sys
from types import ModuleType, SimpleNamespace

import pytest


class PermissionError(Exception):
	pass


class ValidationError(Exception):
	pass


class FakeEmail(SimpleNamespace):
	def __init__(self, calls, **fields):
		super().__init__(**fields)
		self._calls = calls

	def set(self, fieldname, value):
		setattr(self, fieldname, value)

	def save(self, ignore_permissions=False):
		self._calls.append(("save", self.name, self.status, self.email_status, ignore_permissions))

	def check_permission(self, ptype):
		self._calls.append(("check_permission", ptype))
		if not self.readable:
			raise PermissionError(ptype)


def load_inbox(
	monkeypatch,
	visible=True,
	medium="Email",
	readable=True,
	rules=(),
	account="Support",
	user_accounts=("Support",),
	roles=("Inbox User",),
):
	calls = []
	email = FakeEmail(
		calls,
		name="COMM-1",
		communication_medium=medium,
		email_account=account,
		sender="offers@spam.example",
		status="Open",
		email_status="Open",
		readable=readable,
	)

	def throw(message):
		raise ValidationError(message)

	def get_list(doctype, filters, pluck, limit):
		calls.append(("get_list", doctype, filters))
		return [email.name] if visible else []

	def get_doc(arg, name=None):
		if isinstance(arg, dict):
			return SimpleNamespace(
				insert=lambda ignore_permissions=False: calls.append(("insert", arg, ignore_permissions))
			)
		return email

	fake_frappe = ModuleType("frappe")
	fake_frappe._ = lambda text: text
	fake_frappe.whitelist = lambda: lambda fn: fn
	fake_frappe.throw = throw
	fake_frappe.PermissionError = PermissionError
	fake_frappe.get_list = get_list
	fake_frappe.get_doc = get_doc
	fake_frappe.get_roles = lambda: list(roles)
	fake_frappe.session = SimpleNamespace(user="inbox@example.com")
	fake_frappe.db = SimpleNamespace(
		get_value=lambda doctype, filters: "RULE" if filters["email_id"] in rules else None,
		exists=lambda doctype, filters: (
			doctype == "User Email"
			and filters["parent"] == "inbox@example.com"
			and filters["email_account"] in user_accounts
		),
	)
	monkeypatch.setitem(sys.modules, "frappe", fake_frappe)

	import reyal_core.inbox as inbox

	return importlib.reload(inbox), email, calls


def saves(calls):
	return [call for call in calls if call[0] == "save"]


def test_close_saves_only_the_status_without_write_permission(monkeypatch):
	inbox, _email, calls = load_inbox(monkeypatch)

	inbox.mark_as_closed_open("COMM-1", "Closed")

	assert calls[0] == ("get_list", "Communication", {"name": "COMM-1"})
	assert ("check_permission", "read") in calls
	assert saves(calls) == [("save", "COMM-1", "Closed", "Open", True)]


def test_reopen_sets_status_open(monkeypatch):
	inbox, email, _calls = load_inbox(monkeypatch)
	email.status = "Closed"

	inbox.mark_as_closed_open("COMM-1", "Open")

	assert email.status == "Open"


def test_close_refuses_any_other_status(monkeypatch):
	inbox, _email, calls = load_inbox(monkeypatch)

	with pytest.raises(ValidationError):
		inbox.mark_as_closed_open("COMM-1", "Linked")
	assert saves(calls) == []


def test_trash_sets_email_status_only(monkeypatch):
	inbox, _email, calls = load_inbox(monkeypatch)

	inbox.mark_as_trash("COMM-1")

	assert saves(calls) == [("save", "COMM-1", "Open", "Trash", True)]


def test_spam_adds_a_rule_for_the_emails_own_sender(monkeypatch):
	inbox, _email, calls = load_inbox(monkeypatch)

	inbox.mark_as_spam("COMM-1", sender="someone-else@example.com")

	inserts = [call for call in calls if call[0] == "insert"]
	assert inserts == [
		("insert", {"doctype": "Email Rule", "email_id": "offers@spam.example", "is_spam": 1}, True)
	]
	assert saves(calls) == [("save", "COMM-1", "Open", "Spam", True)]


def test_spam_keeps_an_existing_rule(monkeypatch):
	inbox, email, calls = load_inbox(monkeypatch, rules=("offers@spam.example",))

	inbox.mark_as_spam("COMM-1", sender="offers@spam.example")

	assert not [call for call in calls if call[0] == "insert"]
	assert email.email_status == "Spam"


@pytest.mark.parametrize(
	"action",
	[
		lambda inbox: inbox.mark_as_closed_open("COMM-1", "Closed"),
		lambda inbox: inbox.mark_as_trash("COMM-1"),
		lambda inbox: inbox.mark_as_spam("COMM-1", "offers@spam.example"),
	],
)
@pytest.mark.parametrize(
	"state",
	[
		{"visible": False},  # not in one of the user's email accounts
		{"medium": "Chat"},  # not an email
		{"readable": False},  # linked to a document the user cannot read
		{"account": "Sales"},  # readable, but another account's email
		{"account": None},  # readable, but in no email account
		{"roles": ("Sales User",), "user_accounts": ()},  # can read the email, has no email account
	],
)
def test_emails_the_user_cannot_see_are_refused(monkeypatch, action, state):
	inbox, _email, calls = load_inbox(monkeypatch, **state)

	with pytest.raises(PermissionError):
		action(inbox)
	assert saves(calls) == []
	assert not [call for call in calls if call[0] == "insert"]


def test_hooks_route_frappes_inbox_actions_here():
	from reyal_core import hooks

	assert hooks.override_whitelisted_methods == {
		"frappe.email.inbox.mark_as_closed_open": "reyal_core.inbox.mark_as_closed_open",
		"frappe.email.inbox.mark_as_trash": "reyal_core.inbox.mark_as_trash",
		"frappe.email.inbox.mark_as_spam": "reyal_core.inbox.mark_as_spam",
	}


@pytest.mark.parametrize("roles", [("System Manager",), ("Super Email User",)])
def test_managers_reach_every_account(monkeypatch, roles):
	inbox, _email, calls = load_inbox(monkeypatch, account="Sales", user_accounts=(), roles=roles)

	inbox.mark_as_trash("COMM-1")

	assert saves(calls) == [("save", "COMM-1", "Open", "Trash", True)]
