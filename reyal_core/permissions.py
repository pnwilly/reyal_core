import json

import frappe

_REPORTED_KEY = "reyal_permission_gaps"


def report_permission_gaps():
	"""Alert System Managers to permission gaps that appeared since the last migrate.

	Once a doctype's permissions are customised, Frappe ignores the app's standard rules,
	so rules an upgrade adds for new fields never apply and the fields stay hidden.
	"""
	try:
		gaps = get_permission_gaps()
		new = sorted(set(gaps) - set(json.loads(frappe.db.get_default(_REPORTED_KEY) or "[]")))
		if new:
			notify_system_managers(new)
		frappe.db.set_default(_REPORTED_KEY, json.dumps(gaps))
	except Exception:
		frappe.log_error(title="Permission gap check failed")


def get_permission_gaps():
	"""Describe each customised doctype's hidden permission levels and dropped standard rules.

	Customised rules outlive a deleted doctype, so doctypes that no longer exist are skipped.
	"""
	custom = _readable_rules("Custom DocPerm")
	standard = _readable_rules("DocPerm")
	gaps = []
	for doctype in sorted(custom):
		if not frappe.db.exists("DocType", doctype):
			continue
		meta = frappe.get_meta(doctype)
		if meta.istable:
			continue
		levels = {field.permlevel for field in meta.fields if field.permlevel}
		granted = {level for _role, level in custom[doctype]}
		gaps += [f"{doctype}: no role can see level {level} fields" for level in sorted(levels - granted)]
		gaps += [
			f"{doctype}: standard rule for {role} at level {level} is missing from the customised rules"
			for role, level in sorted(standard.get(doctype, set()) - custom[doctype])
			if level
		]
	return gaps


def notify_system_managers(gaps):
	"""Send one alert listing the gaps to every enabled System Manager.

	A failed alert is logged per user, so the others still go out and the gaps count as reported.
	"""
	subject = f"{len(gaps)} new permission gap(s) after migrate"
	content = "<br>".join(frappe.utils.escape_html(gap) for gap in gaps)
	for user in _system_managers():
		try:
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"for_user": user,
					"type": "Alert",
					"subject": subject,
					"email_content": content,
				}
			).insert(ignore_permissions=True)
		except Exception:
			frappe.log_error(title=f"Permission gap alert failed for {user}")


def _readable_rules(doctype):
	rules = {}
	for rule in frappe.get_all(doctype, filters={"read": 1}, fields=["parent", "role", "permlevel"]):
		rules.setdefault(rule.parent, set()).add((rule.role, rule.permlevel))
	return rules


def _system_managers():
	managers = frappe.get_all(
		"Has Role", filters={"role": "System Manager", "parenttype": "User"}, pluck="parent"
	)
	return frappe.get_all(
		"User",
		filters={"name": ("in", managers or [""]), "enabled": 1, "user_type": "System User"},
		pluck="name",
	)
