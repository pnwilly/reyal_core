import frappe
from frappe.model.naming import NamingSeries
from frappe.utils import nowdate

from reyal_core.projects import TASK_NAMING, get_last_task_number


def execute():
	"""Count this year's Task-YY# names on from the last Task-YY-N, so no new name reads like an older one."""
	if not frappe.db.exists("DocType", "Task"):
		return
	year = nowdate()[2:4]
	names = frappe.get_all("Task", filters={"name": ("like", f"Task-{year}-%")}, pluck="name")
	last = get_last_task_number(names, year)
	series = NamingSeries(TASK_NAMING)
	if last > series.get_current_value():
		series.update_counter(last)
