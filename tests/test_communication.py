import importlib
import re
import sys
from types import ModuleType, SimpleNamespace


class FakeDoc(dict):
	def __getattr__(self, name):
		return self.get(name)

	def set_onload(self, key, value):
		self.setdefault("__onload", {})[key] = value


USERS = [
	{"name": "jane@staff.example", "full_name": "Jane Wanjiru Doe", "custom_short_name": "Jane D."},
	{"name": "Sam@staff.example", "full_name": "Sam Otieno", "custom_short_name": None},
	{"name": "Administrator", "full_name": "Administrator", "custom_short_name": "Admin"},
]

CONTACT_EMAILS = [
	{"parent": "Amara", "email_id": "amara@northwind.example"},
	{"parent": "Amara", "email_id": "amara.o@northwind.example"},
	{"parent": "Sam Kariuki", "email_id": "Sam@staff.example"},
	{"parent": "Unlinked", "email_id": "unlinked@example.com"},
]

COMPANIES = [{"name": "Lakeside Hotel", "email": "Info@Lakeside.example"}]


def load_communication(monkeypatch):
	calls = []

	def get_all(doctype, filters, fields, order_by=None):
		calls.append((doctype, filters))
		if doctype == "Company":
			emails = filters["email"][1]
			return [SimpleNamespace(**row) for row in COMPANIES if row["email"].lower() in emails]
		names = filters.get("name", filters.get("parent"))[1]
		rows = USERS if doctype == "User" else CONTACT_EMAILS
		key = "name" if doctype == "User" else "parent"
		return [SimpleNamespace(**row) for row in rows if row[key] in names]

	fake_utils = ModuleType("frappe.utils")
	fake_utils.split_emails = lambda text: [part.strip() for part in text.split(",") if part.strip()]
	fake_utils.extract_email_id = lambda text: (re.search(r"<([^>]+)>", text) or [None, text])[1].strip()
	titles = {("Project", "PROJ-0001"): "Fleet Tyre Rollout 2027", ("Customer", "Acme"): "Acme"}
	title_fields = {"Project": "project_name", "Customer": "customer_name", "User": None}
	fake_frappe = ModuleType("frappe")
	fake_frappe.get_all = get_all
	fake_frappe.get_meta = lambda doctype: SimpleNamespace(title_field=title_fields.get(doctype))
	fake_frappe.db = SimpleNamespace(get_value=lambda doctype, name, field: titles.get((doctype, name)))
	fake_frappe.utils = fake_utils
	monkeypatch.setitem(sys.modules, "frappe", fake_frappe)
	monkeypatch.setitem(sys.modules, "frappe.utils", fake_utils)

	import reyal_core.communication as communication

	return importlib.reload(communication), calls


def link(doctype, name):
	return FakeDoc(link_doctype=doctype, link_name=name)


def test_addressed_contacts_match_linked_contacts_by_address(monkeypatch):
	communication, calls = load_communication(monkeypatch)
	doc = FakeDoc(
		sender="Amara Okafor <AMARA@northwind.example>",
		recipients="sam@staff.example, unlinked@example.com",
		timeline_links=[link("Contact", "Amara"), link("Contact", "Sam Kariuki"), link("Supplier", "S1")],
	)

	assert communication.get_addressed_contacts(doc) == {
		"amara@northwind.example": "Amara",
		"sam@staff.example": "Sam Kariuki",
	}
	assert calls[0][1]["parent"] == ("in", ["Amara", "Sam Kariuki"])


def test_addressed_contacts_skip_the_query_without_linked_contacts(monkeypatch):
	communication, calls = load_communication(monkeypatch)
	doc = FakeDoc(sender="amara@northwind.example", timeline_links=[link("Supplier", "S1")])

	assert communication.get_addressed_contacts(doc) == {}
	assert calls == []


def test_short_names_cover_the_reference_and_timeline_users(monkeypatch):
	communication, calls = load_communication(monkeypatch)
	doc = FakeDoc(
		reference_doctype="User",
		reference_name="Administrator",
		timeline_links=[
			link("User", "jane@staff.example"),
			link("User", "Sam@staff.example"),
			link("Supplier", "Acme"),
		],
	)

	assert communication.get_short_names(doc) == {
		"administrator": "Admin",
		"jane@staff.example": "Jane D.",
		"sam@staff.example": "Sam Otieno",
	}
	assert calls[0][1] == {"name": ("in", ["Administrator", "Sam@staff.example", "jane@staff.example"])}


def test_short_names_ignore_addresses(monkeypatch):
	communication, calls = load_communication(monkeypatch)
	doc = FakeDoc(sender="jane@staff.example", recipients="Administrator")

	assert communication.get_short_names(doc) == {}
	assert calls == []


def test_onload_sends_names_only_for_email(monkeypatch):
	communication, _ = load_communication(monkeypatch)
	links = [link("Contact", "Amara")]
	email = FakeDoc(
		communication_medium="Email",
		sender="amara@northwind.example",
		reference_doctype="User",
		reference_name="jane@staff.example",
		timeline_links=links,
	)
	phone = FakeDoc(communication_medium="Phone", sender="amara@northwind.example", timeline_links=links)
	communication.add_names(email)
	communication.add_names(phone)

	assert email["__onload"] == {
		"contacts": {"amara@northwind.example": "Amara"},
		"companies": {},
		"short_names": {"jane@staff.example": "Jane D."},
		"reference_title": None,
	}
	assert "__onload" not in phone


def test_addressed_companies_match_company_emails_case_blind(monkeypatch):
	communication, calls = load_communication(monkeypatch)
	doc = FakeDoc(sender="amara@northwind.example", recipients="Lakeside Hotel <info@lakeside.example>")

	assert communication.get_addressed_companies(doc) == {"info@lakeside.example": "Lakeside Hotel"}
	assert calls[0] == ("Company", {"email": ("in", ["amara@northwind.example", "info@lakeside.example"])})


def test_reference_title_only_when_it_differs_from_the_name(monkeypatch):
	communication, _ = load_communication(monkeypatch)

	assert communication.get_reference_title(
		FakeDoc(reference_doctype="Project", reference_name="PROJ-0001")
	) == ("Fleet Tyre Rollout 2027")
	assert (
		communication.get_reference_title(FakeDoc(reference_doctype="Customer", reference_name="Acme"))
		is None
	)
	assert (
		communication.get_reference_title(
			FakeDoc(reference_doctype="User", reference_name="jane@staff.example")
		)
		is None
	)
	assert communication.get_reference_title(FakeDoc()) is None


def load_link_filter(monkeypatch, company_emails=("info@lakeside.example",)):
	"""Load communication with a fake frappe holding the hotel's own Contact and a booking site's."""
	contact_emails = {"info@lakeside.example": "Info Lakeside", "noreply@bookings.example": "Noreply"}
	contact_links = {"Info Lakeside": [("Customer", "C0002")], "Noreply": [("Supplier", "S0003")]}

	def get_all(doctype, filters=None, fields=None, pluck=None, order_by=None):
		if doctype == "Company":
			return list(company_emails)
		if doctype == "Contact Email":
			return [contact_emails[email] for email in filters["email_id"][1] if email in contact_emails]
		rows = [link for contact in filters["parent"][1] for link in contact_links.get(contact, [])]
		return [SimpleNamespace(link_doctype=doctype, link_name=name) for doctype, name in rows]

	communication, _ = load_communication(monkeypatch)
	communication.frappe.get_all = get_all
	return communication


def booking_email(**fields):
	links = [
		link("Contact", "Info Lakeside"),
		link("Contact", "Noreply"),
		link("Customer", "C0002"),
		link("Supplier", "S0003"),
	]
	doc = FakeDoc(
		communication_medium="Email",
		sender="noreply@bookings.example",
		recipients="info@lakeside.example",
		timeline_links=links,
		**fields,
	)
	doc.set = lambda fieldname, value: doc.__setitem__(fieldname, value)
	return doc


def linked(doc):
	return [(row.link_doctype, row.link_name) for row in doc.timeline_links]


def test_company_email_does_not_link_its_contact_or_party(monkeypatch):
	communication = load_link_filter(monkeypatch)
	doc = booking_email()
	communication.drop_company_email_links(doc)

	assert linked(doc) == [("Contact", "Noreply"), ("Supplier", "S0003")]


def test_reference_link_is_kept_even_when_the_company_email_brings_it(monkeypatch):
	communication = load_link_filter(monkeypatch)
	doc = booking_email(reference_doctype="Customer", reference_name="C0002")
	communication.drop_company_email_links(doc)

	assert ("Customer", "C0002") in linked(doc)


def test_links_stay_when_no_company_email_is_addressed(monkeypatch):
	communication = load_link_filter(monkeypatch, company_emails=("accounts@other.example",))
	doc = booking_email()
	communication.drop_company_email_links(doc)

	assert len(doc.timeline_links) == 4


def test_link_filter_ignores_other_mediums(monkeypatch):
	communication = load_link_filter(monkeypatch)
	doc = booking_email()
	doc["communication_medium"] = "Phone"
	communication.drop_company_email_links(doc)

	assert len(doc.timeline_links) == 4
