#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Do the tests notice broken code? Each row below breaks one safety property in a throwaway copy
of scripts/ and expects the matching test file to fail. A row that stays green is a hole in the
tests. Your working tree is not touched. Run: python3 tests/mutation_check.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# (test file, script, original text, broken text, what the break means)
MUTATIONS = [
    ("test_memory_vcs.py", "memory_vcs.py",
     'commit(folder, "before restoring %s to %s" % (name, rev), name)', "pass",
     "restore forgets to save the current text"),
    ("test_memory_vcs.py", "memory_vcs.py", "if not apply or current == target:",
     "if current == target:", "restore writes without --apply"),
    ("test_memory_vcs.py", "memory_vcs.py", '"* -text -filter', '"* text=auto -filter',
     "git rewrites line endings"),
    ("test_memory_conflict_heal.py", "memory_conflict_heal.py", "if add and self.apply:",
     "if add:", "preview writes the index"),
    ("test_memory_conflict_heal.py", "memory_conflict_heal.py", "        return not only\n",
     "        return True\n", "a disputed copy counts as absorbed"),
    ("test_memory_conflict_heal.py", "memory_conflict_heal.py",
     "if os.path.exists(os.path.join(self.backup, name)):", "if False:",
     "the second merge overwrites the backup"),
    ("test_memory_harvest.py", "memory_harvest.py",
     'r["status"], r["dest"] = "DIFFERENT", side', 'r["status"], r["dest"] = "NEW", twin',
     "a different namesake is treated as new"),
    ("test_memory_harvest.py", "memory_harvest.py", "elif len(versions[key]) > 1:", "elif False:",
     "two sources with one name are not seen as a clash"),
    ("test_memory_harvest.py", "memory_harvest.py", "elif brought and not recarry:", "elif False:",
     "resolved copies come back"),
    ("test_memory_inject_lint.py", "memory_inject_lint.py",
     'return text[:4] + "***"', "return text", "secrets are printed"),
    ("test_memory_inject_lint.py", "memory_inject_lint.py",
     'line = html.unescape(INVISIBLE.sub("", line))', "line = html.unescape(line)",
     "a zero-width character hides a phrase"),
    ("test_memory_inject_lint.py", "memory_inject_lint.py",
     "new = [text for key, text in findings if key not in known]",
     "new = [text for key, text in findings]", "the baseline is ignored"),
    ("test_memory_coverage.py", "memory_orphan_cover.py", "and f not in covered)",
     "and f not in str(covered))", "coverage is a substring test again"),
    ("test_memory_coverage.py", "memory_orphan_cover.py", "        return link_only(title, target)\n",
     '        return ("- [%s](%s)" % (title, target))[:MAX_LINE]\n', "a long file name is cut"),
    ("test_memory_coverage.py", "memory_guard.py", "- covered)\n    live",
     "- covered - covered) if False else []\n    live", "the guard ignores conflict-only notes"),
    ("test_memory_coverage.py", "memory_orphan_cover.py", "    target = link_name(fname)\n",
     "    target = fname\n", "an odd file name is covered again on every run"),
    ("test_memory_conflict_heal.py", "memory_common.py", "    path = os.path.realpath(path)\n", "",
     "a symlinked index is replaced by a plain file"),
    ("test_memory_inject_lint.py", "memory_inject_lint.py", "onerror=stop", "onerror=None",
     "a locked folder is skipped in silence"),
    ("test_memory_epistemic_statements.py", "memory_epistemic.py",
     "    hay = statement_text(text)\n", '    hay = text or ""\n', "code is read as a statement"),
    ("test_memory_epistemic_statements.py", "memory_epistemic.py", "n.slug in settled or ", "",
     "the heir is reported as an open twin"),
]


def main():
    """Run every mutation, return 1 if a test stayed green or a mutation no longer applies."""
    bad = 0
    for test, script, old, new, meaning in MUTATIONS:
        with tempfile.TemporaryDirectory(prefix="mut-") as tmp:
            copy = os.path.join(tmp, "scripts")
            shutil.copytree(os.path.join(HERE, "..", "scripts"), copy,
                            ignore=shutil.ignore_patterns("__pycache__"))
            path = os.path.join(copy, script)
            with open(path, encoding="utf-8", newline="") as f:
                text = f.read()
            if text.count(old) != 1:
                bad += 1
                print("STALE   %s: %s" % (script, meaning))
                continue
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(text.replace(old, new))
            p = subprocess.run([sys.executable, os.path.join(HERE, test)], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, env=dict(os.environ,
                                                                  MEMORY_TIDY_SCRIPTS=copy))
            out = p.stdout.decode("utf-8", "replace")
            caught = p.returncode != 0 and "  FAIL " in out
            bad += not caught
            first = next((x[7:].split("  -- ")[0] for x in out.splitlines()
                          if x.startswith("  FAIL ")), out.strip()[-200:])
            print("%s %s: %s\n          red check: %s" % ("caught " if caught else "MISSED ",
                                                         script, meaning, first))
    print("\n%s" % ("RED: %d mutation(s) not caught" % bad if bad
                    else "GREEN: all %d mutations caught" % len(MUTATIONS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
