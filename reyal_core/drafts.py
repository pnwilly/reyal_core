import frappe
from frappe import _

from reyal_core.accounts import ACCOUNTING_SERIES, TYPED_SERIES

LINKED_ROWS = (
	("Comment", "reference_name", "reference_doctype"),
	("Communication", "reference_name", "reference_doctype"),
	("File", "attached_to_name", "attached_to_doctype"),
	("ToDo", "reference_name", "reference_type"),
	("Version", "docname", "ref_doctype"),
)


def set_draft_series(doc, method=None):
	"""Give a new document the series reyal_core sets, such as TRF for an internal transfer payment.

	A series copied from an older document, such as TL-.YY.MM.## on a duplicated asset, is replaced.
	"""
	doc.naming_series = series_for(doc)


def check_invoice_series(doc, method=None):
	"""Stop a saved Sales Invoice draft whose Is Return no longer matches its INV- or RINV- number."""
	if doc.is_new() or doc.docstatus != 0 or doc.naming_series == typed_series(doc):
		return
	kind = _("return") if doc.is_return else _("invoice")
	frappe.throw(
		_("{0} is numbered for another type. Create a new {1} instead of changing Is Return.").format(
			doc.name, kind
		)
	)


def keep_draft_name_current(doc, method=None):
	"""Rename a saved draft whose name no longer matches its series and dates."""
	if doc.is_new() or doc.docstatus != 0 or doc.get("amended_from"):
		return
	series = series_for(doc)
	if not series:
		return
	previous = doc.get_doc_before_save()
	old_series = (previous.get("naming_series") or series_for(previous)) if previous else series
	if doc.meta.has_field("naming_series") and doc.naming_series != series:
		doc.naming_series = series
		if previous:
			previous.naming_series = series
	if not doc.name.startswith(get_prefix(series, doc)):
		rename_draft(doc, series, old_series, previous)


def series_for(doc):
	if doc.doctype in TYPED_SERIES:
		return typed_series(doc)
	if doc.meta.has_field("naming_series"):
		options = [option for option in (doc.meta.get_options("naming_series") or "").split("\n") if option]
		return doc.naming_series if doc.naming_series in options or not options else options[0]
	autoname = doc.meta.autoname or ""
	return autoname if "#" in autoname else None


def typed_series(doc):
	"""The series for this document's type, from the Series options reyal_core sets."""
	fieldname, prefixes, default = TYPED_SERIES[doc.doctype]
	prefix = prefixes.get(get_type_value(doc, fieldname), default)
	options = (doc.meta.get_options("naming_series") or "").split("\n")
	series = next((option for option in options if option.split(".")[0] == prefix), None)
	if not series:
		expected = next(s for s in ACCOUNTING_SERIES[doc.doctype] if s.split(".")[0] == prefix)
		frappe.throw(_("{0} has no {1} series. Migrate to set {2}.").format(doc.doctype, prefix, expected))
	return series


def get_type_value(doc, fieldname):
	"""A Stock Entry's purpose is read from its type, since ERPNext copies it only after naming."""
	if doc.doctype == "Stock Entry" and doc.stock_entry_type:
		return frappe.get_cached_value("Stock Entry Type", doc.stock_entry_type, "purpose")
	return doc.get(fieldname)


def get_prefix(series, doc):
	from frappe.model.naming import NamingSeries

	return NamingSeries(series).get_prefix(doc)


def rename_draft(doc, series, old_series, previous=None):
	"""Rename a draft in place to the next name in series and give back its old number if it was the last.

	The open form follows the new name through localname. Only drafts of submittable doctypes are
	renamed, so no other document links to the old name.
	"""
	from frappe.model.naming import make_autoname, revert_series_if_last
	from frappe.model.rename_doc import rename_parent_and_child

	old_name = doc.name
	new_name = make_autoname(series, doc.doctype, doc)
	rename_parent_and_child(doc.doctype, old_name, new_name, doc.meta)
	rename_linked_rows(doc.doctype, old_name, new_name)
	revert_series_if_last(old_series, old_name, previous or doc)
	doc.name = new_name
	doc.localname = old_name
	for child in doc.get_all_children():
		child.parent = new_name


def rename_linked_rows(doctype, old_name, new_name):
	from frappe.query_builder import Field

	for table, name_field, type_field in LINKED_ROWS:
		frappe.qb.update(table).set(Field(name_field), new_name).where(
			(Field(type_field) == doctype) & (Field(name_field) == old_name)
		).run()
