"""Report what is unreleased since the last version tag and whether the batch is due a release."""

import os
import re
import subprocess

CODE_LINES_DUE = 200
NOT_CODE = (":!tests", ":!*.md")


def git(*args: str) -> str:
	return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


def count_code_lines(numstat: str) -> int:
	"""Added plus removed lines from `git diff --numstat`; binary files count as none."""
	total = 0
	for row in numstat.splitlines():
		added, removed, _ = row.split("\t", 2)
		if added != "-":
			total += int(added) + int(removed)
	return total


def new_patches(patches_diff: str) -> list[str]:
	"""Patch entries added to patches.txt, from its `git diff -U0`."""
	added = (
		line[1:].strip()
		for line in patches_diff.splitlines()
		if line.startswith("+") and not line.startswith("+++")
	)
	return [line for line in added if line and not line.startswith(("[", "#"))]


def is_release_due(code_lines: int, patches: list[str]) -> bool:
	return code_lines >= CODE_LINES_DUE or bool(patches)


def summary(tag: str, version: str, code_lines: int, patches: list[str], commits: int) -> str:
	if version != tag.removeprefix("v"):
		verdict = f"Releases v{version}; the tag is created when this reaches the version branch."
	elif is_release_due(code_lines, patches):
		verdict = "Release due: add `bump: version X` as the last commit of this PR."
	else:
		verdict = "No release needed yet; changelog notes go under `[Unreleased]`."
	return (
		f"### Release\n\nSince {tag}: {code_lines} code lines (tests and Markdown excluded), "
		f"{len(patches)} new patches, {commits} commits.\n\n{verdict}\n"
	)


def main():
	tag = git("describe", "--tags", "--abbrev=0", "--match", "v*")
	version = re.search(r'__version__ = "([^"]+)"', git("show", "HEAD:reyal_core/__init__.py"))[1]
	code_lines = count_code_lines(git("diff", "--numstat", tag, "HEAD", "--", ".", *NOT_CODE))
	patches = new_patches(git("diff", "-U0", tag, "HEAD", "--", "reyal_core/patches.txt"))
	commits = int(git("rev-list", "--count", "--no-merges", f"{tag}..HEAD"))
	text = summary(tag, version, code_lines, patches, commits)
	print(text)
	if os.environ.get("GITHUB_STEP_SUMMARY"):
		with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as file:
			file.write(text)


if __name__ == "__main__":
	main()
