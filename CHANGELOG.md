# Changelog

## Unreleased

### Added
- `memory_vcs.py`: git history of a memory folder, kept outside that folder. [docs](docs/memory-vcs.md)
- `memory_inject_lint.py`: reports prompt injection, invisible characters and secrets in notes. [docs](docs/memory-inject-lint.md)
- `memory_conflict_heal.py`: absorbs sync-conflict copies without losing a line. [docs](docs/memory-conflict-heal.md)
- `memory_harvest.py`: brings home notes saved under another project. [docs](docs/memory-harvest.md)
- `memory_epistemic.py`: `twins_checked: [slug]` in a closed note silences a twin you have read.
- `tests/mutation_check.py`: breaks a copy of the scripts on purpose and expects the tests to fail.

### Changed
- The scripts now share `memory_common.py`. When updating, copy it along with the others.
- `memory_epistemic.py --lint` exits 2 only when there is something to act on. Correction notes are
  listed as FYI and no longer set the exit code. The `--json` report gains `actionable` and `reference`.
- A note is covered only by a real link to its exact file name. A bare mention of the name does not
  count any more, so the guard may report orphans it used to miss.

### Fixed
- `memory_vcs.py snapshot --all` and `memory_harvest.py`: one locked folder or note is named and no longer
  stops the rest. Exit code 1.
- Guard and orphan coverer: a pointer to `old-deploy.md` also "covered" `deploy.md`.
- Guard: dead pointers and duplicates with capital letters in the file name were not seen.
- Guard: a note whose only pointer sits in a conflict copy is now named before you delete the copy.
- Orphan coverer: a very long file name was cut, which made a dead link and a new line on every run.
- Orphan coverer: a file name with `%20` or an unpaired bracket gets an encoded link that works.
- Orphan coverer: a typo such as `--dryrun` ran for real. Unknown flags are now refused.
- Orphan coverer: a note that is not UTF-8 left garbage characters in the archive.
- `memory_epistemic.py --lint`: marker words inside code or in a slash list of state names, and a
  no-entry sign next to a date, were read as "this note is refuted". The note named in
  `superseded_by` was reported as an open twin.
- `test_memory_epistemic_breaker.py` failed on a machine without PyYAML.
