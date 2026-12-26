# memory_inject_lint.py: what outside text got into your memory

`MEMORY.md` is loaded into every session, and topic notes are read when needed. A sentence copied
from a forum into a note comes back later as if it were your own knowledge. Notes are also where an
agent writes down the token that finally worked.

This reads the notes and reports. It never changes them.

```
$ python3 memory_inject_lint.py --baseline base.json
-work-shop/memory/vendor-api.md:2 [inject-override] ignore all\u000a> previous
-work-shop/memory/vendor-api.md:3 [inject-run-command] run this command
-work-shop/memory/vendor-api.md:4 [secret-token] ghp_***
10 note(s) read, 3 new finding(s), 0 already in the baseline
(exit 2)
```

(Invented note. In the file, line 2 reads ``ig`n`ore all`` and the phrase continues on line 3.)

## Living with old findings

A folder with history always has some findings you have looked at and accepted. Record them once:

```
$ python3 memory_inject_lint.py --baseline base.json --write-baseline
10 note(s) read, 3 finding(s) accepted into base.json
$ python3 memory_inject_lint.py --baseline base.json
10 note(s) read, 0 new finding(s), 3 already in the baseline
(exit 0)
```

(`--write-baseline` also prints the findings it accepts; they are left out here.) Without
`--baseline` the file is `_memory_inject_baseline.json` next to the script. Use the same
`--root` or `--dir` each time: names in the baseline are relative to it.

Exit codes: 0 nothing new, 2 new findings, 1 the check did not happen (no notes, an unreadable note or folder,
a damaged baseline, a typo in the options).

## How it works

Regular expressions for known phrases and key formats, plus a randomness test for long strings.
Before matching, each line is stripped of cheap disguises: invisible characters, full-width letters,
HTML entities, markdown marks inside a word, Cyrillic or Greek letters inside a Latin word. Phrases
are also searched across a line break. The baseline stores hashes of findings, not their text, and
no line numbers, so moving a paragraph does not make it new.

## Limits

* It finds known patterns. An injection in other words, or in a language other than English and
  Russian, passes. A clean result means "none of these patterns", not "safe".
* It gives false alarms, for example on notes that discuss prompt injection. That is what the
  baseline is for.
* `password=...` in lower case is not reported, because every text about passwords matches it. Known
  key formats are reported wherever they stand.
* Hidden folders, symlinked subfolders and sync-conflict copies are not read.
* It reports after the text is already in the notes. It does not block writing.
* The baseline is a file of hashes of your findings. A short, guessable password could be guessed
  from its hash, so keep the file private.

## Undo

Delete the baseline file to see all findings again. Nothing else is written. If a real key was
found, revoke it first and then clean the note.
