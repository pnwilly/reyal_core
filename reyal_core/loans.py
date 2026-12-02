import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from reyal_core.naming import set_property

OTHER_PURPOSE = "Other"
_PURPOSE_IS_OTHER = f"eval:doc.loan_purpose=='{OTHER_PURPOSE}'"

# Lending v16 replaced the free-text Reason (`description`) with a Loan Purpose link, but kept the
# column. Reusing the fieldname brings the reasons written before the upgrade back onto the form.
REASON_FIELD = {
	"Loan Application": [
		{
			"fieldname": "description",
			"fieldtype": "Small Text",
			"label": "Reason",
			"insert_after": "loan_purpose",
			"depends_on": _PURPOSE_IS_OTHER,
			"mandatory_depends_on": _PURPOSE_IS_OTHER,
			"allow_on_submit": 1,
			"description": "Why the loan is needed, when no Loan Purpose fits",
			"module": "Reyal",
		}
	]
}


def set_loan_purpose_reason():
	"""Ask for a free-text Reason when the Loan Purpose is Other, on sites that have Lending."""
	if not frappe.db.exists("DocType", "Loan Application"):
		return
	create_custom_fields(REASON_FIELD, ignore_validate=True, update=True)
	set_property(
		"Loan Application-loan_purpose-allow_on_submit",
		"Loan Application",
		"loan_purpose",
		"allow_on_submit",
		"1",
		"Check",
	)
	frappe.clear_cache(doctype="Loan Application")
