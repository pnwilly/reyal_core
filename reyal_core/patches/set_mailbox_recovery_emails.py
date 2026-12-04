import frappe

from reyal_core.mailbox import get_settings, has_company_mailbox


def execute():
	"""Give mailboxes made before the recovery email was synced their Personal Email as reset address."""
	settings = get_settings()
	if not settings:
		return
	for employee in frappe.get_all(
		"Employee",
		filters={"status": "Active", "company_email": ("like", f"%@{settings.domain}")},
		fields=["name", "status", "company_email"],
	):
		if has_company_mailbox(employee, settings):
			frappe.enqueue("reyal_core.mailbox.recovery_email_job", employee=employee.name)
