import frappe

from reyal_core.naming import get_naming_date, set_naming

# Staff documents start with S, and are named by the month their change takes effect.
STAFF_NAMING = {
	"Employee Promotion": "SPR-.PROMYY.PROMMM.#",
	"Employee Transfer": "STR-.TRFYY.TRFMM.#",
}


def promotion_year(doc, variable=None):
	"""Two-digit year of the Promotion Date, for the PROMYY naming variable."""
	return get_naming_date(doc, "promotion_date").strftime("%y")


def promotion_month(doc, variable=None):
	"""Two-digit month of the Promotion Date, for the PROMMM naming variable."""
	return get_naming_date(doc, "promotion_date").strftime("%m")


def transfer_year(doc, variable=None):
	"""Two-digit year of the Transfer Date, for the TRFYY naming variable."""
	return get_naming_date(doc, "transfer_date").strftime("%y")


def transfer_month(doc, variable=None):
	"""Two-digit month of the Transfer Date, for the TRFMM naming variable."""
	return get_naming_date(doc, "transfer_date").strftime("%m")


def set_staff_naming():
	"""Name promotions and transfers by the month they take effect, on sites that have HRMS."""
	for doctype, naming in STAFF_NAMING.items():
		if frappe.db.exists("DocType", doctype):
			set_naming(doctype, naming)
