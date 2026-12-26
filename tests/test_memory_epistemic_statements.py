#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for memory_epistemic.py --lint: a marker must be a statement, and the exit code must mean
that something has to be done."""
import json
import os
import tempfile

from _harness import check, finish, run, write

NOTE = "---\nname: %s\ndescription: %s\nmetadata:\n  type: project\n%s---\n\n%s\n"


def lint(notes):
    """-> (exit code, parsed --json report) for a throwaway folder. notes: slug -> (desc, meta,
    body)."""
    with tempfile.TemporaryDirectory(prefix="mepi-") as tmp:
        for slug, (desc, meta, body) in notes.items():
            write(os.path.join(tmp, "demo", "memory"), slug + ".md", NOTE % (slug, desc, meta, body))
        rc, out = run("memory_epistemic.py", "--lint", "--json", "--root", tmp, "--book-file",
                      os.path.join(tmp, "book.jsonl"))
        return rc, json.loads(out)


for name, body in (("a code span", "states are `OPEN, SUPERSEDED`"),
                   ("a code block", "```\nstatus: REFUTED\n```\n"),
                   ("a slash list", "ends in DROP/SUPERSEDED/RETIRED"),
                   ("a dated no-entry sign", "\u26d4 never push on Friday, rule of 2026-01-02")):
    rc, rep = lint({"engine": ("how the engine works", "", body)})
    check("%s is vocabulary, not a verdict" % name, rc == 0 and not rep["findings"]["A"], rep)

rc, rep = lint({"port": ("REFUTED: the port is not 8080", "", "text")})
check("a note that calls itself refuted still exits 2", rc == 2 and rep["actionable"] == 1, rep)
rc, rep = lint({"port": ("which port we use", "", "The old claim was REFUTED by a test.")})
check("a correction note is listed but is not work", rc == 0 and rep["reference"] == 1
      and rep["actionable"] == 0, rep)

SAME = "billing gateway timeout retries webhook ledger"
CLOSED = "  status: superseded\n  superseded_by: %s\n%s"
rc, rep = lint({"billing-gateway-timeout-old": (SAME, CLOSED % ("elsewhere", ""), SAME),
                "billing-gateway-timeout-new": (SAME, "", SAME)})
check("an open twin of a closed note is reported", rc == 2 and len(rep["findings"]["B"]) == 1, rep)
rc, rep = lint({"billing-gateway-timeout-old":
                (SAME, CLOSED % ("billing-gateway-timeout-new", ""), SAME),
                "billing-gateway-timeout-new": (SAME, "", SAME)})
check("the named heir is not an open twin", rc == 0 and not rep["findings"]["B"], rep)
rc, rep = lint({"billing-gateway-timeout-old":
                (SAME, CLOSED % ("elsewhere", "  twins_checked: [billing-gateway-timeout-new]\n"),
                 SAME),
                "billing-gateway-timeout-new": (SAME, "", SAME)})
check("a twin you have checked stays quiet", rc == 0 and not rep["findings"]["B"], rep)
finish()
