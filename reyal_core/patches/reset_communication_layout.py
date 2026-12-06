import frappe


def execute():
	"""Put Communication back on its stock layout: drop a Customize Form field order and hand-added breaks.

	A saved field order moved From and To above Subject, outside the sections the email view hides, so they
	showed again under the email header. Breaks hold no data; system-generated custom fields are kept.
	"""
	frappe.db.delete("Property Setter", {"doc_type": "Communication", "property": "field_order"})
	breaks = frappe.get_all(
		"Custom Field",
		filters={
			"dt": "Communication",
			"fieldtype": ("in", ["Section Break", "Column Break", "Tab Break"]),
			"is_system_generated": 0,
		},
		pluck="name",
	)
	for name in breaks:
		frappe.delete_doc("Custom Field", name, ignore_permissions=True, force=True)
	frappe.clear_cache(doctype="Communication")
