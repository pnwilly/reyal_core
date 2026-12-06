import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / ".github" / "scripts" / "release_status.py"
spec = importlib.util.spec_from_file_location("release_status", SCRIPT)
release_status = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release_status)


def test_code_lines_add_both_sides_and_skip_binary_files():
	numstat = (
		"10\t2\treyal_core/communication.py\n-\t-\treyal_core/public/logo.png\n0\t5\treyal_core/hooks.py"
	)

	assert release_status.count_code_lines(numstat) == 17
	assert release_status.count_code_lines("") == 0


def test_new_patches_are_the_added_entries_only():
	diff = (
		"diff --git a/reyal_core/patches.txt b/reyal_core/patches.txt\n"
		"--- a/reyal_core/patches.txt\n"
		"+++ b/reyal_core/patches.txt\n"
		"@@ -9,0 +10,2 @@\n"
		"+reyal_core.patches.drop_company_email_links\n"
		"+\n"
		"-reyal_core.patches.removed_one\n"
	)

	assert release_status.new_patches(diff) == ["reyal_core.patches.drop_company_email_links"]


def test_release_is_due_at_the_line_threshold_or_with_any_patch():
	assert release_status.is_release_due(200, []) is True
	assert release_status.is_release_due(199, []) is False
	assert release_status.is_release_due(5, ["reyal_core.patches.example"]) is True


def test_summary_names_the_next_step():
	due = release_status.summary("v0.0.31", "0.0.31", 202, ["p"], 5)
	quiet = release_status.summary("v0.0.31", "0.0.31", 40, [], 1)
	bumped = release_status.summary("v0.0.31", "0.0.32", 202, ["p"], 6)

	assert "Since v0.0.31: 202 code lines (tests and Markdown excluded), 1 new patches, 5 commits." in due
	assert "Release due: add `bump: version X`" in due
	assert "No release needed yet" in quiet
	assert "Releases v0.0.32" in bumped
