import importlib
import json
import sys
from types import SimpleNamespace

RULES = {
	"Custom DocPerm": [
		("Supplier", "Purchase User", 0),
		("Supplier", "Purchase User", 2),
		("Retired Summary", "Employee", 0),
	],
	"DocPerm": [
		("Supplier", "Purchase User", 0),
		("Supplier", "Purchase Master Manager", 1),
		("Customer", "Sales User", 1),
	],
}
FIELDS = {"Supplier": [0, 1, 2], "Supplier Item": [3]}


class FakeFrappe(SimpleNamespace):
	def __init__(self, reported=None, managers=("admin@example.com",)):
		self.defaults = {"reyal_permission_gaps": json.dumps(reported or [])}
		self.inserted = []
		self.errors = []
		self.managers = list(managers)
		super().__init__(
			db=SimpleNamespace(
				get_default=self.defaults.get,
				set_default=self.defaults.__setitem__,
				exists=lambda doctype, name: name in FIELDS,
			),
			utils=SimpleNamespace(escape_html=lambda text: text.replace("<", "&lt;")),
			log_error=lambda title: self.errors.append(title),
		)

	def get_all(self, doctype, filters=None, fields=None, pluck=None):
		if doctype in RULES:
			return [SimpleNamespace(parent=p, role=r, permlevel=lvl) for p, r, lvl in RULES[doctype]]
		return self.managers

	def get_meta(self, doctype):
		if doctype not in FIELDS:
			raise LookupError(f"DocType {doctype} not found")
		fields = [SimpleNamespace(permlevel=level) for level in FIELDS.get(doctype, [])]
		return SimpleNamespace(istable=doctype == "Supplier Item", fields=fields)

	def get_doc(self, values):
		return SimpleNamespace(insert=lambda ignore_permissions: self.inserted.append(values))


def load(monkeypatch, fake):
	monkeypatch.setitem(sys.modules, "frappe", fake)
	sys.modules.pop("reyal_core.permissions", None)
	return importlib.import_module("reyal_core.permissions")


def test_hidden_level_and_dropped_standard_rule_are_gaps(monkeypatch):
	permissions = load(monkeypatch, FakeFrappe())
	assert permissions.get_permission_gaps() == [
		"Supplier: no role can see level 1 fields",
		"Supplier: standard rule for Purchase Master Manager at level 1 is missing from the customised rules",
	]


def test_doctypes_without_customised_rules_are_skipped(monkeypatch):
	permissions = load(monkeypatch, FakeFrappe())
	assert not any(gap.startswith("Customer") for gap in permissions.get_permission_gaps())


def test_rules_left_by_a_deleted_doctype_are_skipped(monkeypatch):
	permissions = load(monkeypatch, FakeFrappe())
	assert not any(gap.startswith("Retired Summary") for gap in permissions.get_permission_gaps())


def test_new_gaps_alert_each_system_manager_once(monkeypatch):
	fake = FakeFrappe(managers=["admin@example.com", "ops@example.com"])
	permissions = load(monkeypatch, fake)
	permissions.report_permission_gaps()
	assert [alert["for_user"] for alert in fake.inserted] == ["admin@example.com", "ops@example.com"]
	assert fake.inserted[0]["subject"] == "2 new permission gap(s) after migrate"

	fake.inserted.clear()
	permissions.report_permission_gaps()
	assert fake.inserted == []


def test_gap_that_returns_after_a_fix_is_reported_again(monkeypatch):
	fake = FakeFrappe(reported=["Supplier: no role can see level 1 fields"])
	permissions = load(monkeypatch, fake)
	permissions.report_permission_gaps()
	assert fake.inserted[0]["subject"] == "1 new permission gap(s) after migrate"
	assert "Purchase Master Manager" in fake.inserted[0]["email_content"]


def test_one_failed_alert_does_not_block_others_or_repeat(monkeypatch):
	fake = FakeFrappe(managers=["broken@example.com", "ops@example.com"])
	insert = fake.get_doc

	def get_doc(values):
		if values["for_user"] == "broken@example.com":
			return SimpleNamespace(insert=lambda ignore_permissions: 1 / 0)
		return insert(values)

	fake.get_doc = get_doc
	permissions = load(monkeypatch, fake)
	permissions.report_permission_gaps()
	assert [alert["for_user"] for alert in fake.inserted] == ["ops@example.com"]
	assert fake.errors == ["Permission gap alert failed for broken@example.com"]

	fake.inserted.clear()
	permissions.report_permission_gaps()
	assert fake.inserted == []


def test_a_failing_check_does_not_stop_migrate(monkeypatch):
	fake = FakeFrappe()
	fake.get_meta = lambda doctype: 1 / 0
	permissions = load(monkeypatch, fake)
	permissions.report_permission_gaps()
	assert fake.errors == ["Permission gap check failed"]
