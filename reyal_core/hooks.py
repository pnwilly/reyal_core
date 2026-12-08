app_name = "reyal_core"
app_title = "Reyal"
app_publisher = "Reyal"
app_description = "Shared Frappe utilities used by Reyal sites and apps"
app_email = "oss@reyal.email"
app_license = "mit"

# Include custom Desk behaviour:
app_include_js = [
	"/assets/reyal_core/js/notification_row_delete_v5.js?v=20261111_02",
	"/assets/reyal_core/js/view_amendment.js?v=20261112_02",
	"/assets/reyal_core/js/series_field.js?v=20261124_01",
	"/assets/reyal_core/js/webmail_link.js?v=20261201_04",
]
app_include_css = [
	"/assets/reyal_core/css/notification_row_delete_v5.css?v=20261111_02",
	"/assets/reyal_core/css/communication_form.css?v=20261206_01",
]
doctype_js = {
	"Communication": "public/js/communication_form.js",
	"Employee": "public/js/employee_mailbox.js",
}

naming_series_variables = {
	"ENDYY": "reyal_core.payroll.payroll_end_year",
	"ENDMM": "reyal_core.payroll.payroll_end_month",
	"FROMYY": "reyal_core.payroll.from_year",
	"FROMMM": "reyal_core.payroll.from_month",
	"PAYYY": "reyal_core.payroll.payroll_year",
	"PAYMM": "reyal_core.payroll.payroll_month",
	"POSTYY": "reyal_core.naming.posting_year",
	"POSTMM": "reyal_core.naming.posting_month",
	"DATEYY": "reyal_core.naming.date_year",
	"DATEMM": "reyal_core.naming.date_month",
	"TRANSYY": "reyal_core.naming.transaction_year",
	"TRANSMM": "reyal_core.naming.transaction_month",
	"PURYY": "reyal_core.assets.purchase_year",
	"PURMM": "reyal_core.assets.purchase_month",
	"FAILYY": "reyal_core.assets.failure_year",
	"FAILMM": "reyal_core.assets.failure_month",
	"PROMYY": "reyal_core.staff.promotion_year",
	"PROMMM": "reyal_core.staff.promotion_month",
	"TRFYY": "reyal_core.staff.transfer_year",
	"TRFMM": "reyal_core.staff.transfer_month",
	"ABBR": "reyal_core.naming.company_abbr",
}

extend_doctype_class = {"Share Transfer": ["reyal_core.shares.ShareTransferFolio"]}

# Install / migrate hooks:

after_install = "reyal_core.setup.install.after_install"
after_migrate = [
	"reyal_core.setup.install.after_install",
	"reyal_core.permissions.report_permission_gaps",
]

# Document events:

_SET_SERIES = "reyal_core.drafts.set_draft_series"
_DATED_DRAFT = {"before_validate": "reyal_core.drafts.keep_draft_name_current"}
_SERIES_DRAFT = {"before_insert": _SET_SERIES, **_DATED_DRAFT}

before_request = [
	"reyal_core.overrides.apply_patches",
	"reyal_core.amendments.patch_amended_deletion",
	"reyal_core.amendments.patch_amended_naming",
]
before_job = ["reyal_core.amendments.patch_amended_deletion", "reyal_core.amendments.patch_amended_naming"]

# Inbox Users can close, trash and mark as spam the emails they can see, without write permission.
override_whitelisted_methods = {
	"frappe.email.inbox.mark_as_closed_open": "reyal_core.inbox.mark_as_closed_open",
	"frappe.email.inbox.mark_as_trash": "reyal_core.inbox.mark_as_trash",
	"frappe.email.inbox.mark_as_spam": "reyal_core.inbox.mark_as_spam",
}

doc_events = {
	"*": {
		"on_trash": "reyal_core.amendments.keep_series_of_amended_original",
	},
	"User": {
		"on_update": "reyal_core.user.compute_short_name",
	},
	"Communication": {
		"onload": "reyal_core.communication.add_names",
		"validate": "reyal_core.communication.drop_company_email_links",
	},
	"Employee": {
		"onload": "reyal_core.mailbox.add_mailbox_actions",
		"on_update": [
			"reyal_core.mailbox.close_on_leaving",
			"reyal_core.mailbox.sync_recovery_email",
		],
	},
	# Doctypes whose Series field reyal_core sets take that series on insert, replacing one copied from an
	# older document, and their drafts are renamed when a date moves them to another period.
	"Asset": _SERIES_DRAFT,
	"Asset Capitalization": _SERIES_DRAFT,
	"Asset Repair": _SERIES_DRAFT,
	"Additional Salary": _SERIES_DRAFT,
	"Delivery Note": _SERIES_DRAFT,
	"Holiday List Assignment": _SERIES_DRAFT,
	"Journal Entry": _SERIES_DRAFT,
	"Material Request": _SERIES_DRAFT,
	"Payment Entry": _SERIES_DRAFT,
	"Purchase Invoice": _SERIES_DRAFT,
	"Purchase Order": _SERIES_DRAFT,
	"Purchase Receipt": _SERIES_DRAFT,
	"Quotation": _SERIES_DRAFT,
	"Sales Order": _SERIES_DRAFT,
	"Stock Entry": _SERIES_DRAFT,
	"Stock Reconciliation": _SERIES_DRAFT,
	"Supplier Quotation": _SERIES_DRAFT,
	"Shareholder": {"before_insert": _SET_SERIES},
	# Sales Invoices are never renamed, so their numbers stay in the order they are entered.
	"Sales Invoice": {
		"before_insert": _SET_SERIES,
		"before_validate": "reyal_core.drafts.check_invoice_series",
	},
	# Doctypes named by a fixed pattern ignore the Series field; their drafts are only renamed.
	"Asset Movement": _DATED_DRAFT,
	"Asset Value Adjustment": _DATED_DRAFT,
	"Share Transfer": _DATED_DRAFT,
	"Payroll Entry": _DATED_DRAFT,
	"Salary Structure Assignment": _DATED_DRAFT,
	"Employee Promotion": _DATED_DRAFT,
	"Employee Transfer": _DATED_DRAFT,
}
