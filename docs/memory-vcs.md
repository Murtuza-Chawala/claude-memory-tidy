# memory_vcs.py: get the old text of a note back

An agent rewrites its notes in place. A sync tool replaces them. When a rule you relied on is
suddenly different, the previous wording is nowhere. Running `git init` inside the memory folder is
not a good answer if the folder is synced: the sync tool carries `.git` to the other machines too.

This keeps the git directory somewhere else and only points it at the memory folder.

```
$ python3 memory_vcs.py snapshot --reason "before the cleanup"
6ca2eedf45  2 note(s)  ~/.claude/projects/-work-shop/memory

$ python3 memory_vcs.py diff deploy
--- revision HEAD
+++ on disk now
@@ -1,3 +1,2 @@
-Deploy goes through port 8080.
-Ask before touching the queue.
+Deploy goes through port 9090.

$ python3 memory_vcs.py restore deploy --rev 6ca2eed            # preview, writes nothing
$ python3 memory_vcs.py restore deploy --rev 6ca2eed --apply
...
restored. To undo: memory_vcs.py restore deploy.md --rev 9299bb4981 --apply
```

(Output from a run on invented notes. The home path is shortened, the `restore` diff is left out.)

If you have several memory folders, name one with `--dir`. `snapshot --all` records every one that
has notes.

## How it works

Each memory folder gets its own git directory under `~/.local/share/memory-vcs`
(`MEMORY_VCS_HOME` changes that), readable only by you. Your own git config, hooks and attributes
are ignored and line endings are stored as they are, so a restore returns the same bytes. `restore
--apply` first records the current text, checks that the history can return it, and only then swaps
the file. A read-only note is refused.

A snapshot happens only when you ask for one. To take one at the end of every Claude Code turn, add
this to `~/.claude/settings.json`:

```json
{"hooks": {"Stop": [{"hooks": [{"type": "command", "timeout": 30,
  "command": "python3 ~/.claude/scripts/memory_vcs.py snapshot --all"}]}]}}
```

## Limits

* It knows only what was recorded. A change made and undone between two snapshots is lost.
* Only `*.md` files at the top level of the folder. Subfolders and symlinks are skipped.
* The history belongs to the folder path. If the project folder is renamed or moved, a new history
  starts and the old one stays under `~/.local/share/memory-vcs`.
* It does not know who made a change; the log shows when it was recorded.
* The history keeps secrets too. If a token was in a note, removing it from the note does not remove
  it from the history. Revoke the token.
* An edit by another program in the instant between the last check and the swap would be overwritten.
* It is not a backup: the history is on the same disk.

## Undo

A restore prints the command that reverses it. To stop using the tool, remove the hook and delete
the history folder; your notes do not depend on it.
