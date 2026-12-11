import frappe

from reyal_core.naming import set_naming

# Tasks are named by the year they are created, such as Task-261 for the first task of 2026.
TASK_NAMING = "Task-.YY.#"


def set_project_naming():
	"""Name tasks by the year they are created, on sites that have ERPNext."""
	if frappe.db.exists("DocType", "Task"):
		set_naming("Task", TASK_NAMING)


def get_last_task_number(names, year):
	"""The highest N among task names of the older form Task-YY-N for the two-digit year."""
	prefix = f"Task-{year}-"
	numbers = (name[len(prefix) :] for name in names if name.startswith(prefix))
	return max((int(number) for number in numbers if number.isdigit()), default=0)
