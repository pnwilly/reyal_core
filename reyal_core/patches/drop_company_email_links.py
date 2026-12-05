import frappe

from reyal_core.communication import drop_company_email_links, get_company_emails, get_contact_links


def execute():
	"""Remove the links a company's own email address added to emails saved before the validate hook."""
	stray = {name for doctype, name in get_contact_links(get_company_emails()) if doctype == "Contact"}
	if not stray:
		return
	emails = frappe.get_all(
		"Communication Link",
		filters={
			"parenttype": "Communication",
			"link_doctype": "Contact",
			"link_name": ("in", sorted(stray)),
		},
		pluck="parent",
		distinct=True,
	)
	for name in emails:
		doc = frappe.get_doc("Communication", name)
		before = {row.name for row in doc.timeline_links}
		drop_company_email_links(doc)
		removed = before - {row.name for row in doc.timeline_links}
		if removed:
			frappe.db.delete("Communication Link", {"name": ("in", sorted(removed))})
