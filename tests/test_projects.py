def test_task_naming_is_created_and_owned_by_reyal(load_with_fake_frappe):
	projects, calls = load_with_fake_frappe("reyal_core.projects", ("Task",))
	projects.set_project_naming()

	assert [call[1][:4] for call in calls if call[0] == "make"] == [("Task", None, "autoname", "Task-.YY.#")]
	assert [call for call in calls if call[0] == "set_value"] == [
		("set_value", "Task-main-autoname", {"value": "Task-.YY.#", "module": "Reyal"})
	]


def test_task_naming_is_skipped_without_erpnext(load_with_fake_frappe):
	projects, calls = load_with_fake_frappe("reyal_core.projects")
	projects.set_project_naming()

	assert calls == []


def test_last_task_number_reads_only_the_older_names_of_that_year(load_with_fake_frappe):
	projects, _ = load_with_fake_frappe("reyal_core.projects")
	names = ["Task-26-9", "Task-26-41", "Task-25-700", "Task-2650", "Task-26-41-1", "TASK-2026-00099"]

	assert projects.get_last_task_number(names, "26") == 41
	assert projects.get_last_task_number(names, "27") == 0
