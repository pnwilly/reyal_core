"""Close, trash and spam for users who can see an email but not edit it.

Frappe's own inbox actions save the whole Communication, so they need write permission, which the
Inbox User role does not have. These replacements check that the user can see the email in their
inbox, then change only the one status field.
"""

import frappe
from frappe import _


@frappe.whitelist()
def mark_as_closed_open(communication: str, status: str):
	"""Set an email's status to Open or Closed."""
	if status not in ("Open", "Closed"):
		frappe.throw(_("Status must be Open or Closed."))
	set_email_field(communication, "status", status)


@frappe.whitelist()
def mark_as_trash(communication: str):
	"""Move an email to the trash."""
	set_email_field(communication, "email_status", "Trash")


@frappe.whitelist()
def mark_as_spam(communication: str, sender: str | None = None):
	"""Mark an email as spam and add a spam rule for its sender.

	The rule uses the email's own sender; the sender the form sends is ignored, so the call cannot add a
	rule for an address that is not on the email.
	"""
	doc = get_visible_email(communication)
	if doc.sender and not frappe.db.get_value("Email Rule", {"email_id": doc.sender}):
		frappe.get_doc({"doctype": "Email Rule", "email_id": doc.sender, "is_spam": 1}).insert(
			ignore_permissions=True
		)
	save_email_field(doc, "email_status", "Spam")


def set_email_field(communication: str, fieldname: str, value: str):
	save_email_field(get_visible_email(communication), fieldname, value)


def save_email_field(doc, fieldname: str, value: str):
	doc.set(fieldname, value)
	doc.save(ignore_permissions=True)


def get_visible_email(communication: str):
	"""Return the email when the user can see it in their inbox; refuse otherwise."""
	visible = frappe.get_list("Communication", filters={"name": communication}, pluck="name", limit=1)
	if not visible:
		raise frappe.PermissionError(_("You cannot see this email."))
	doc = frappe.get_doc("Communication", communication)
	if doc.communication_medium != "Email":
		raise frappe.PermissionError(_("Only emails can be closed, trashed or marked as spam here."))
	if not in_own_email_account(doc):
		raise frappe.PermissionError(_("This email is not in one of your email accounts."))
	doc.check_permission("read")
	return doc


def in_own_email_account(doc) -> bool:
	"""System Managers and Super Email Users reach every account; others only the ones on their user."""
	if {"System Manager", "Super Email User"} & set(frappe.get_roles()):
		return True
	return bool(doc.email_account) and bool(
		frappe.db.exists(
			"User Email",
			{"parenttype": "User", "parent": frappe.session.user, "email_account": doc.email_account},
		)
	)
