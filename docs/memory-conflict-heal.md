# memory_conflict_heal.py: absorb sync-conflict copies without losing a line

When two machines change the same file, Syncthing keeps one version and renames the other to
`MEMORY.sync-conflict-20260102-030405-ABCDEFG.md`. If the copy is the one with yesterday's three new
pointers, those notes are now invisible. Deleting the copy "to clean up" makes that permanent.

```
$ python3 memory_conflict_heal.py --dir ~/.claude/projects/-work-shop/memory --apply --retire
[~/.claude/projects/-work-shop/memory] 2 conflict copy(ies)
  NEEDS YOU deploy.sync-conflict-20260102-030405-ABCDEFG.md: line only in the copy: Deploy goes through port 7070.
  ADD LINE  MEMORY.md: - [Refunds](refunds.md) — ask finance first
  RETIRED   MEMORY.sync-conflict-20260102-030405-ABCDEFG.md
  backup: backup/conflicts--work-shop-20261226-141531-98711
1 item(s) waiting
(exit 2)
```

(Invented notes, paths shortened.) Start without `--apply`: it prints the same plan and writes
nothing.

## How it works

* **The original is gone:** the newest copy gets its name back. An existing file is never replaced.
* **A copy of an index** (`MEMORY.md`, the archive, a `hub-*.md`): pointer lines that no index has
  are appended word for word, if the note they name exists. Pointers you moved to the archive or a
  hub count as present, so tidied lines do not come back.
* **A copy of a note:** if every line is already in the live note, there is nothing to merge.
  Otherwise the lines are printed and you decide. Two versions of one statement cannot be merged by
  a script.

Without `--dir` it works on the folders this machine owns according to `memory_scope.json`, and
stops with an error if this machine is not declared there. Copies
stay where they are unless you add `--retire`, which moves the fully absorbed ones to the backup
folder.

Exit codes: 0 nothing left, 2 something waits for `--apply` or for you, 1 error.

## Limits

* Only Syncthing's naming (`name.sync-conflict-DATE-TIME-ID.md`). Dropbox and iCloud name their
  copies differently and are not recognised.
* Lines are compared as a set. A copy that has the same lines in another order counts as absorbed.
* If an entry exists on both sides with different wording, the live wording stays and the difference
  is only counted. The copy, with its wording, is in the backup after `--retire`.
* If you removed a pointer from every index on purpose but kept the note, it will be offered again.
* A note you deleted on purpose comes back if a conflict copy of it is still there. The preview
  shows it as `RESTORE`; delete the copy first if you do not want it.
* A read-only index is left alone and reported as `NEEDS YOU`.
* Top level of the folder only.

## Undo

The backup folder printed at the end holds each index as it was before the run, and every retired
copy. Copy the files back. A restored note is a new file: delete it. The backup location follows
`MEMORY_TIDY_BACKUP`, by default the same folder `memory_tidy.sh` uses.
