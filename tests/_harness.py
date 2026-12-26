#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared helpers for the newer test files: run a script, build a folder, count checks.

MEMORY_TIDY_SCRIPTS points the tests at another copy of scripts/. tests/mutation_check.py uses it
to prove that the tests fail when the code is broken.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.environ.get("MEMORY_TIDY_SCRIPTS") or os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
fails = []


def check(name, cond, detail=""):
    """Print one line per check and remember the failures."""
    print(("  ok   " if cond else "  FAIL ") + name
          + ("  -- " + str(detail)[:600] if detail and not cond else ""))
    if not cond:
        fails.append(name)


def run(script, *args, **env):
    """-> (exit code, stdout + stderr) of one tool."""
    full = dict(os.environ, PYTHONIOENCODING="utf-8", **env)
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, script)] + list(args), env=full,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace").replace("\r\n", "\n")


def write(folder, name, text):
    """Create a file (bytes stay as given) and return its path."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    with open(path, "wb") as f:
        f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
    return path


def read(*parts):
    """Exact bytes of a file."""
    with open(os.path.join(*parts), "rb") as f:
        return f.read()


def finish():
    """Verdict line and exit code, same wording as the older test files."""
    print("\nRED: %d failing -> %s" % (len(fails), ", ".join(fails)) if fails
          else "\nGREEN: all tests pass")
    sys.exit(1 if fails else 0)
