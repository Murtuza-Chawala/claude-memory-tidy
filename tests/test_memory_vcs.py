#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for memory_vcs.py: history outside the folder, exact restore, refusal to lose text."""
import os
import tempfile

from _harness import check, finish, read, run, write

with tempfile.TemporaryDirectory(prefix="mvcs-") as tmp:
    projects = os.path.join(tmp, "projects")
    mem = os.path.join(projects, "demo", "memory")
    env = {"MEMORY_VCS_HOME": os.path.join(tmp, "history"), "MEMORY_PROJECTS_ROOT": projects}
    first = b"---\nname: deploy\n---\r\nport 8080\n"        # mixed line endings must survive
    write(mem, "deploy.md", first)
    write(mem, "old.md", "to be deleted\n")
    write(mem, "deploy.sync-conflict-20260101-000000-ABCDEFG.md", "copy\n")
    os.makedirs(os.path.join(projects, "empty", "memory"))

    rc, out = run("memory_vcs.py", "log", **env)
    check("log without a history says so and creates nothing",
          rc == 1 and "no history yet" in out and not os.path.exists(env["MEMORY_VCS_HOME"]), out)
    rc, out = run("memory_vcs.py", "snapshot", "--reason", "first", **env)
    check("snapshot records two notes, not the conflict copy", rc == 0 and "2 note(s)" in out, out)
    check("nothing is added to the memory folder", len(os.listdir(mem)) == 3, os.listdir(mem))
    rc, out = run("memory_vcs.py", "snapshot", **env)
    check("second snapshot has nothing to record", rc == 0 and "no change" in out, out)

    write(mem, "deploy.md", "port 9090\n")
    os.remove(os.path.join(mem, "old.md"))
    rc, out = run("memory_vcs.py", "diff", "deploy", **env)
    check("diff shows what changed since the last snapshot",
          "-port 8080" in out and "+port 9090" in out, out)
    # The edit was never snapshotted: restore itself has to save it before the swap.
    rc, out = run("memory_vcs.py", "restore", "deploy", "--rev", "HEAD", **env)
    check("restore without --apply only previews",
          rc == 0 and "preview only" in out and read(mem, "deploy.md") == b"port 9090\n", out)
    rc, out = run("memory_vcs.py", "restore", "deploy", "--rev", "HEAD", "--apply", **env)
    check("restore brings back the exact bytes", rc == 0 and read(mem, "deploy.md") == first, out)
    undo = out[out.index("To undo: memory_vcs.py ") + 23:].split() if "To undo" in out else ["log"]
    rc, out = run("memory_vcs.py", *undo, **env)
    check("the printed undo command returns the unsaved text",
          rc == 0 and read(mem, "deploy.md") == b"port 9090\n", out)
    check("no temp file is left behind", len(os.listdir(mem)) == 2, os.listdir(mem))

    rc, out = run("memory_vcs.py", "log", "deploy", **env)
    check("log lists the snapshots of one note", rc == 0 and "first" in out
          and "restored deploy.md" in out, out)
    rev = [x for x in out.splitlines() if x.endswith("first")][0].split()[0]
    rc, out = run("memory_vcs.py", "restore", "old", "--rev", rev, "--apply", **env)
    check("a deleted note comes back", rc == 0 and read(mem, "old.md") == b"to be deleted\n", out)
    rc, out = run("memory_vcs.py", "show", "deploy", "--rev", "--help", **env)
    check("an option in place of a revision is refused", rc == 1, out)
    rc, out = run("memory_vcs.py", "log", "nope", **env)
    check("an unknown note is an error, not an empty log", rc == 1 and "no such note" in out, out)
    rc, out = run("memory_vcs.py", "snapshot", "--dir", mem,
                  **dict(env, MEMORY_VCS_HOME=os.path.join(mem, "h")))
    check("a history inside the memory folder is refused",
          rc == 1 and not os.path.exists(os.path.join(mem, "h")), out)

    write(os.path.join(projects, "second", "memory"), "a.md", "x\n")
    rc, out = run("memory_vcs.py", "log", **env)
    check("with several folders it asks which one", rc == 1 and "--dir" in out, out)
    rc, out = run("memory_vcs.py", "snapshot", "--all", **env)
    check("--all covers both and skips the empty folder", rc == 0
          and len(out.splitlines()) == 2, out)

    if os.name != "nt" and os.geteuid() != 0:
        write(mem, "deploy.md", "port 7070\n")
        shut = os.path.join(projects, "aaa-shut", "memory")
        write(shut, "x.md", "x\n")
        write(os.path.join(projects, "bbb-shut", "memory"), "y.md", "y\n")
        os.chmod(shut, 0)
        os.chmod(os.path.join(projects, "bbb-shut"), 0)
        rc, out = run("memory_vcs.py", "snapshot", "--all", **env)
        os.chmod(shut, 0o755)
        os.chmod(os.path.join(projects, "bbb-shut"), 0o755)
        check("--all names a locked folder and still records the others",
              rc == 1 and "aaa-shut" in out and "bbb-shut" in out and "1 note(s)" in out, out)

    rc, out = run("memory_vcs.py", "snapshot", "--all",
                  **dict(env, MEMORY_PROJECTS_ROOT=os.path.join(tmp, "nowhere")))
    check("--all with no folders says that nothing was recorded", rc == 1 and "nothing" in out, out)
    rc, out = run("memory_vcs.py", "snapshot", "--dir", mem, **dict(env, PATH=tmp))
    check("a missing git is a reason, not a traceback",
          rc == 1 and "git did not start" in out and "Traceback" not in out, out)
finish()
