# memory_harvest.py: notes that were saved under another project

Claude Code keeps one memory folder per project. All worktrees and subfolders of one git repository
share it, according to the
[Claude Code documentation](https://code.claude.com/docs/en/memory#storage-location) as read in
December 2026. Folders outside git and separate clones each get their own. A lesson learned in such a
folder is saved there, and the project you work in every day never recalls it. Nothing reports this:
the note exists, just not for you.

```
$ python3 memory_harvest.py --home=-work-shop
CLASH     -work-shop-try1/cache.md  -> cache.from-work-shop-try1-7428.md
NEW       -work-shop-try1/stripe-webhooks.md
CLASH     -work-shop-try2/cache.md  -> cache.from-work-shop-try2-a62e.md
3 note(s) to bring home, 2 of them need your decision (nothing written; add --apply)
(exit 2)
```

(Invented projects.) Here two folders hold a `cache.md` that says opposite things. `--apply` copies
all three and adds the pointers to the archive, which is not loaded automatically:

```
- [cache.from-work-shop-try1-7428](cache.from-work-shop-try1-7428.md) — The cache is safe to drop.
- [Stripe webhooks](stripe-webhooks.md) — retries arrive twice, dedupe by event id
- [cache.from-work-shop-try2-a62e](cache.from-work-shop-try2-a62e.md) — The cache is NOT safe to drop: it holds sessions.
```

Read both, write one `cache.md`, delete the two parked files and their archive lines. They will not
come back.

`--home` is a folder name under `~/.claude/projects`. Such names usually start with a dash, so write
`--home=...` with the equals sign.

## How it works

Every note in the other projects is compared with the home project by name and content. The original
is never moved or changed, and a file that exists at home is never overwritten: a different version
is parked beside it. Names that differ only in letter case count as the same, because on macOS and
Windows they are one file. `_harvested.json` in the home folder remembers what was delivered, so a
copy you edited or deleted afterwards is not delivered again. `--recarry` ignores that memory.

Projects that look tended by someone (a `hub-*.md`, or a `MEMORY.md` over 4000 bytes) and projects
under `never` in `memory_scope.json` are skipped with a printed reason. `--from=PATTERN` limits the
sources and lets a tended project through.

Exit codes: 0 nothing left, 2 something waits for `--apply` or for you, 1 error. A note or folder that cannot be read is named, the
rest is still handled, and the exit code is 1.

## Limits

* It cannot tell whether a note belongs at home. Unrelated projects are sources too, so read the
  preview and narrow it with `--from`.
* Links inside a carried note still point to neighbours that stayed behind.
* It compares bytes, not meaning: the same lesson under two names arrives twice.
* Top-level notes only.

## Undo

Delete the copied files and the "Brought home" block in `MEMORY-archive.md` (its previous version is
in the printed backup folder). Keep `_harvested.json` if they should stay away, delete it if you want
them offered again.
