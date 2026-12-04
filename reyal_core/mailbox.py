"""Company mailboxes on Purelymail, created and closed from the Employee form.

A site opts in through Reyal Settings, and HR picks the departments whose staff get a mailbox by
ticking Gets Company Email on the Department. Staff set their own password: the mailbox is created
with their personal email as its recovery address, and the welcome email tells them to use
Forgot password. No password is ever shown, sent or stored by the ERP. The recovery address follows
the employee's Personal Email while the mailbox is open, and is removed when the mailbox is closed.
"""

import re
import secrets
import unicodedata

import frappe
import requests
from frappe import _

API_URL = "https://purelymail.com/api/v0/"
LOGIN_URL = "https://purelymail.com/user/login"
MAILBOX_ROLES = {"HR Manager", "System Manager"}
LOCAL_PART = re.compile(r"^[a-z0-9]+([._-][a-z0-9]+)*$")
# The description of the reset method the ERP owns; methods with any other description are left alone.
RECOVERY_LABEL = "Personal email"


# Address rules


def suggest_local_part(full_name):
	"""First name and last-name initial, e.g. "Brian Williams Adeya" gives "brian.a"."""
	words = [_ascii_word(word) for word in (full_name or "").split()]
	words = [word for word in words if word]
	if not words:
		return ""
	if len(words) == 1:
		return words[0]
	return f"{words[0]}.{words[-1][0]}"


def _ascii_word(word):
	plain = unicodedata.normalize("NFKD", word).encode("ascii", "ignore").decode()
	return re.sub(r"[^a-z0-9]", "", plain.lower())


def split_address(address, domain):
	"""The local part of an address on the mail domain; throws for anything else."""
	address = (address or "").strip().lower()
	local, _at, address_domain = address.partition("@")
	if address_domain != domain or not LOCAL_PART.match(local):
		frappe.throw(
			_("Use an address like name.x@{0}, with letters, digits, dots or hyphens.").format(domain)
		)
	return local


# Settings and eligibility


def get_settings():
	"""The site's mailbox settings, or None when company mailboxes are off."""
	settings = frappe.get_cached_doc("Reyal Settings")
	if not settings.get("enable_company_mailboxes"):
		return None
	return frappe._dict(
		domain=(settings.mailbox_domain or "").strip().lower(),
		fallback=(settings.mailbox_fallback_address or "").strip().lower(),
	)


def can_manage_mailboxes():
	return bool(MAILBOX_ROLES & set(frappe.get_roles()))


def can_create(employee, settings):
	"""An active employee in a Gets Company Email department, with no login and no company email."""
	return bool(
		settings
		and employee.status == "Active"
		and not employee.user_id
		and not employee.company_email
		and employee.department
		and frappe.get_cached_value("Department", employee.department, "custom_company_email")
	)


def has_company_mailbox(employee, settings):
	return bool(settings and (employee.company_email or "").lower().endswith("@" + settings.domain))


def add_mailbox_actions(doc, method=None):
	"""Tell the Employee form which mailbox buttons to show."""
	settings = get_settings()
	if not settings or not can_manage_mailboxes():
		return
	doc.set_onload(
		"company_mailbox",
		{
			"can_create": can_create(doc, settings),
			"can_close": doc.status == "Left" and has_company_mailbox(doc, settings),
		},
	)


# Purelymail


def purelymail(method, payload):
	token = frappe.get_single("Reyal Settings").get_password("purelymail_api_token", raise_exception=False)
	if not token:
		frappe.throw(_("Set the Purelymail API key in Reyal Settings."))
	response = requests.post(
		API_URL + method,
		json=payload,
		headers={"Purelymail-Api-Token": token},
		timeout=30,
	)
	data = response.json() if response.content else {}
	if data.get("type") != "success":
		frappe.throw(
			_("Purelymail refused {0}: {1}").format(method, data.get("message") or response.status_code)
		)
	return data.get("result") or {}


def mailbox_exists(address):
	try:
		purelymail("getUser", {"userName": address})
		return True
	except frappe.ValidationError:
		return False


def address_taken(address):
	return bool(frappe.db.exists("User", address) or mailbox_exists(address))


def reset_methods(address):
	return purelymail("listPasswordReset", {"userName": address}).get("users") or []


# Create


@frappe.whitelist()
def get_mailbox_proposal(employee):
	"""The address the Create Company Mailbox dialog suggests, and whether it is free."""
	doc, settings = _employee_for_create(employee)
	local = suggest_local_part(doc.employee_name)
	address = f"{local}@{settings.domain}" if local else ""
	return {
		"address": address,
		"taken": bool(address) and address_taken(address),
		"personal_email": doc.personal_email,
	}


@frappe.whitelist()
def create_company_mailbox(employee, address):
	"""Create the mailbox, set it as the employee's company email, and send the welcome email."""
	doc, settings = _employee_for_create(employee)
	local = split_address(address, settings.domain)
	address = f"{local}@{settings.domain}"
	if address_taken(address):
		frappe.throw(_("{0} is already taken. Choose another address.").format(address))

	purelymail(
		"createUser",
		{
			"userName": local,
			"domainName": settings.domain,
			# Nobody learns this password: staff set their own through Forgot password.
			"password": secrets.token_urlsafe(24),
			"enablePasswordReset": True,
			"recoveryEmail": doc.personal_email,
			"recoveryEmailDescription": RECOVERY_LABEL,
			"sendWelcomeEmail": False,
		},
	)
	save_recovery_method(address, doc.personal_email, existing=doc.personal_email)

	doc.company_email = address
	doc.prefered_contact_email = "Company Email"
	doc.save()
	doc.add_comment("Info", _("Created company mailbox {0}.").format(address))
	_send_welcome(doc, address)
	return address


def _employee_for_create(employee):
	settings = get_settings()
	if not settings:
		frappe.throw(_("Company mailboxes are off. Turn them on in Reyal Settings."))
	if not can_manage_mailboxes():
		frappe.throw(_("Only HR Managers can create company mailboxes."), frappe.PermissionError)
	doc = frappe.get_doc("Employee", employee)
	doc.check_permission("write")
	if not can_create(doc, settings):
		frappe.throw(
			_(
				"A mailbox is created only for an active employee in a department that gets company email, with no user and no company email."
			)
		)
	if not doc.personal_email:
		frappe.throw(_("Add the employee's Personal Email first. It is where they reset their password."))
	return doc, settings


def _send_welcome(doc, address):
	frappe.sendmail(
		recipients=[doc.personal_email],
		subject=_("Your company email address: {0}").format(address),
		message=_(
			"<p>Hello {0},</p>"
			"<p>Your company email address is <b>{1}</b>.</p>"
			"<p>To set your password:</p>"
			"<ol><li>Open <a href='{2}'>{2}</a> and choose <b>Forgot password</b>.</li>"
			"<li>Enter {1}.</li>"
			"<li>Follow the link we send to this email address and choose your password.</li></ol>"
			"<p>Then sign in at <a href='{2}'>{2}</a> with {1} and your new password.</p>"
		).format(frappe.utils.escape_html(doc.first_name or doc.employee_name), address, LOGIN_URL),
		reference_doctype="Employee",
		reference_name=doc.name,
	)


# Recovery email


def save_recovery_method(address, target, existing=None):
	# A reset link sent to a personal inbox must not also turn off two-factor sign-in.
	purelymail(
		"upsertPasswordReset",
		{
			"userName": address,
			**({"existingTarget": existing} if existing else {}),
			"type": "email",
			"target": target,
			"description": RECOVERY_LABEL,
			"allowMfaReset": False,
		},
	)


def recovery_change(methods, personal_email, domain):
	"""What to do with the ERP's reset method so it matches the Personal Email.

	Returns (action, existing target): "keep", "save" (create, or update the existing target),
	"remove", or "skip" when the Personal Email is on the mail domain and a reset link would land in
	the mailbox it unlocks.
	"""
	target = (personal_email or "").strip().lower()
	ours = [method for method in methods if method.get("description") == RECOVERY_LABEL]
	existing = ours[0]["target"] if ours else None
	if target.endswith("@" + domain):
		return "skip", existing
	if not target:
		return ("remove", existing) if existing else ("keep", None)
	if existing and existing.lower() == target and not ours[0].get("allowMfaReset"):
		return "keep", existing
	return "save", existing


def sync_recovery_email(doc, method=None):
	"""When an employee's Personal Email changes, update their mailbox's reset address after the save."""
	settings = get_settings()
	if not (settings and doc.has_value_changed("personal_email")):
		return
	if doc.status == "Active" and has_company_mailbox(doc, settings):
		frappe.enqueue(
			"reyal_core.mailbox.recovery_email_job",
			employee=doc.name,
			enqueue_after_commit=True,
		)


def recovery_email_job(employee):
	try:
		set_recovery_email(employee)
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title=f"Company mailbox recovery email failed for {employee}")
		frappe.get_doc("Employee", employee).add_comment(
			"Info",
			_(
				"The company mailbox's password reset address could not be updated. To retry, clear Personal Email and save, then enter it again and save."
			),
		)
		frappe.db.commit()


def set_recovery_email(employee):
	"""Point an active employee's mailbox password reset at their Personal Email."""
	settings = get_settings()
	doc = frappe.get_doc("Employee", employee)
	if not (settings and doc.status == "Active" and has_company_mailbox(doc, settings)):
		return
	address = doc.company_email.lower()
	action, existing = recovery_change(reset_methods(address), doc.personal_email, settings.domain)
	if action == "save":
		target = doc.personal_email.strip().lower()
		if existing and existing.lower() != target:
			# Purelymail answers "Reset method not found" when existingTarget names a different
			# address, so add the new method before removing the old one.
			save_recovery_method(address, target)
			purelymail("deletePasswordReset", {"userName": address, "target": existing})
		else:
			save_recovery_method(address, target, existing=existing)
		message = _("Password reset for {0} now goes to {1}.").format(address, target)
	elif action == "remove":
		purelymail("deletePasswordReset", {"userName": address, "target": existing})
		message = _("Password reset for {0} is off: the employee has no Personal Email.").format(address)
	elif action == "skip":
		message = _(
			"Password reset for {0} was not changed: the Personal Email is on {1}, so the reset link would go to the mailbox itself."
		).format(address, settings.domain)
	else:
		return
	doc.add_comment("Info", message)


# Close


def close_on_leaving(doc, method=None):
	"""When an employee is set to Left, close their mailbox after the save commits."""
	settings = get_settings()
	if not (settings and doc.has_value_changed("status") and doc.status == "Left"):
		return
	if has_company_mailbox(doc, settings):
		frappe.enqueue(
			"reyal_core.mailbox.close_mailbox_job",
			employee=doc.name,
			enqueue_after_commit=True,
		)


def close_mailbox_job(employee):
	try:
		close_mailbox(employee)
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title=f"Company mailbox close failed for {employee}")
		frappe.get_doc("Employee", employee).add_comment(
			"Info",
			_(
				"The company mailbox could not be closed. Open the employee and use Close Company Mailbox to retry."
			),
		)
		frappe.db.commit()


@frappe.whitelist()
def close_company_mailbox(employee):
	"""Close a leaver's mailbox from the Employee form, to retry when the automatic close failed."""
	settings = get_settings()
	if not settings or not can_manage_mailboxes():
		frappe.throw(_("Only HR Managers can close company mailboxes."), frappe.PermissionError)
	frappe.get_doc("Employee", employee).check_permission("write")
	return close_mailbox(employee)


def close_mailbox(employee):
	"""Forward new mail to the manager, lock the mailbox, and send HR mail to the personal email."""
	settings = get_settings()
	doc = frappe.get_doc("Employee", employee)
	if doc.status != "Left" or not has_company_mailbox(doc, settings):
		frappe.throw(_("Only a leaver's company mailbox can be closed."))
	address = doc.company_email.lower()
	local = address.split("@")[0]
	target = forward_address(doc, settings)

	rules = purelymail("listRoutingRules", {}).get("rules", [])
	if not any(
		rule["domainName"] == settings.domain and rule["matchUser"] == local and not rule["prefix"]
		for rule in rules
	):
		purelymail(
			"createRoutingRule",
			{
				"domainName": settings.domain,
				"prefix": False,
				"matchUser": local,
				"targetAddresses": [target],
				"catchall": False,
			},
		)
	purelymail("modifyUser", {"userName": address, "newPassword": secrets.token_urlsafe(24)})
	# Otherwise Forgot password would hand the leaver a new password for the locked mailbox.
	for reset_method in reset_methods(address):
		purelymail("deletePasswordReset", {"userName": address, "target": reset_method["target"]})

	if doc.personal_email:
		frappe.db.set_value(
			"Employee",
			doc.name,
			{"prefered_contact_email": "Personal Email", "prefered_email": doc.personal_email},
		)
	doc.add_comment(
		"Info", _("Closed company mailbox {0}. New mail forwards to {1}.").format(address, target)
	)
	return target


def forward_address(doc, settings):
	"""The Reports To manager's company address, or the fallback address in Reyal Settings."""
	if doc.reports_to:
		manager = frappe.db.get_value("Employee", doc.reports_to, ["company_email", "user_id"], as_dict=True)
		for candidate in (manager.company_email, manager.user_id) if manager else ():
			if (candidate or "").lower().endswith("@" + settings.domain):
				return candidate.lower()
	if settings.fallback:
		return settings.fallback
	frappe.throw(_("Set Reports To, or a fallback forwarding address in Reyal Settings."))
