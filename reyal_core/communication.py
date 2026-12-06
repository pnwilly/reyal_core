import frappe
from frappe.utils import extract_email_id, split_emails


def add_names(doc, method=None):
	"""Send the names an email form shows: addressed contacts and companies, linked users and the reference title."""
	if doc.communication_medium != "Email":
		return
	doc.set_onload("contacts", get_addressed_contacts(doc))
	doc.set_onload("companies", get_addressed_companies(doc))
	doc.set_onload("short_names", get_short_names(doc))
	doc.set_onload("reference_title", get_reference_title(doc))


def drop_company_email_links(doc, method=None):
	"""Keep a company's own email address from linking the email to its Contact and that Contact's parties.

	Frappe links every addressed Contact and the documents it links to, so mail to a company's own address
	was tagged with the internal customer whose Contact holds that address. Links that the other
	addresses or the reference bring are kept.
	"""
	if doc.communication_medium != "Email" or not doc.get("timeline_links"):
		return
	addressed = get_addressed_emails(doc)
	company_emails = addressed & get_company_emails()
	if not company_emails:
		return
	stray = get_contact_links(company_emails) - get_contact_links(addressed - company_emails)
	stray.discard((doc.reference_doctype, doc.reference_name))
	doc.set(
		"timeline_links",
		[row for row in doc.timeline_links if (row.link_doctype, row.link_name) not in stray],
	)


def get_company_emails() -> set[str]:
	"""Lowercased emails set on Company records."""
	return {
		email.lower() for email in frappe.get_all("Company", filters={"email": ("is", "set")}, pluck="email")
	}


def get_contact_links(emails: set[str]) -> set[tuple[str, str]]:
	"""The Contacts holding these emails, and the documents those Contacts link to."""
	if not emails:
		return set()
	contacts = set(
		frappe.get_all(
			"Contact Email",
			filters={"parenttype": "Contact", "email_id": ("in", sorted(emails))},
			pluck="parent",
		)
	)
	if not contacts:
		return set()
	rows = frappe.get_all(
		"Dynamic Link",
		filters={"parenttype": "Contact", "parent": ("in", sorted(contacts))},
		fields=["link_doctype", "link_name"],
	)
	return {("Contact", contact) for contact in contacts} | {
		(row.link_doctype, row.link_name) for row in rows
	}


def get_addressed_contacts(doc) -> dict[str, str]:
	"""Map each lowercased address on the From, To, Cc and Bcc lines to its linked Contact."""
	emails = get_addressed_emails(doc)
	contacts = get_linked_names(doc, "Contact")
	if not emails or not contacts:
		return {}

	rows = frappe.get_all(
		"Contact Email",
		filters={"parenttype": "Contact", "parent": ("in", sorted(contacts))},
		fields=["parent", "email_id"],
		order_by="parent asc",
	)
	matches = {}
	for row in rows:
		email = (row.email_id or "").lower()
		if email in emails:
			matches.setdefault(email, row.parent)
	return matches


def get_reference_title(doc) -> str | None:
	"""The reference document's title, when its doctype has a title field that differs from the name."""
	if not doc.reference_doctype or not doc.reference_name:
		return None
	title_field = frappe.get_meta(doc.reference_doctype).title_field
	if not title_field:
		return None
	title = frappe.db.get_value(doc.reference_doctype, doc.reference_name, title_field)
	return title if title and title != doc.reference_name else None


def get_short_names(doc) -> dict[str, str]:
	"""Map the lowercased ID of each linked user to their short name."""
	user_ids = get_linked_names(doc, "User")
	if not user_ids:
		return {}

	users = frappe.get_all(
		"User",
		filters={"name": ("in", sorted(user_ids))},
		fields=["name", "full_name", "custom_short_name"],
	)
	return {
		user.name.lower(): user.custom_short_name or user.full_name
		for user in users
		if user.custom_short_name or user.full_name
	}


def get_addressed_emails(doc) -> set[str]:
	"""Lowercased emails on the From, To, Cc and Bcc lines."""
	addresses = [doc.sender or ""]
	for field in ("recipients", "cc", "bcc"):
		addresses.extend(split_emails(doc.get(field) or ""))
	emails = {extract_email_id(address).lower() for address in addresses if address}
	emails.discard("")
	return emails


def get_addressed_companies(doc) -> dict[str, str]:
	"""Companies whose own email address is on the From, To, Cc or Bcc line, by lowercased address."""
	emails = get_addressed_emails(doc)
	if not emails:
		return {}
	rows = frappe.get_all("Company", filters={"email": ("in", sorted(emails))}, fields=["name", "email"])
	return {row.email.lower(): row.name for row in rows}


def get_linked_names(doc, doctype: str) -> set[str]:
	"""Documents of one type the email links to, as its reference or a timeline link."""
	links = [(doc.reference_doctype, doc.reference_name)]
	links.extend((row.link_doctype, row.link_name) for row in doc.get("timeline_links") or [])
	return {name for link_doctype, name in links if link_doctype == doctype and name}
