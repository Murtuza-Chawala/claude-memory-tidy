#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for memory_harvest.py: strays are found, home is never overwritten, your verdict stands."""
import os
import tempfile

from _harness import check, finish, read, run, write

with tempfile.TemporaryDirectory(prefix="mharv-") as tmp:
    root = os.path.join(tmp, "projects")
    env = {"MEMORY_TIDY_BACKUP": os.path.join(tmp, "backup")}

    def mem(project):
        """Memory folder of a project."""
        return os.path.join(root, project, "memory")

    def harvest(*args):
        """Run against the invented home project."""
        return run("memory_harvest.py", "--root", root, "--home=-app", *args, **env)

    home = mem("-app")
    write(home, "MEMORY.md", "# Index\n- [Deploy](deploy.md) — port\n")
    write(home, "deploy.md", "home version\n")
    write(home, "same.md", "identical\n")
    write(mem("-app-try1"), "MEMORY.md", "# Index\n")
    write(mem("-app-try1"), "stray.md", b"---\nname: Stray\ndescription: found elsewhere\n---\r\nx\n")
    write(mem("-app-try1"), "Deploy.md", "other version\n")       # same name on macOS and Windows
    write(mem("-app-try1"), "same.md", "identical\n")
    write(mem("-app-try1"), "clash.md", "claim\n")
    write(mem("-app-try2"), "clash.md", "refutation\n")
    write(mem("-app-try2"), "blank.md", "")
    write(mem("-other"), "hub-x.md", "# Hub\n")
    write(mem("-other"), "owned.md", "curated elsewhere\n")
    before = {f: read(home, f) for f in os.listdir(home)}

    rc, out = harvest()
    check("scan exits 2 and writes nothing", rc == 2
          and before == {f: read(home, f) for f in os.listdir(home)}, out)
    for status, note in (("NEW", "stray.md"), ("DIFFERENT", "Deploy.md"), ("SAME", "same.md"),
                         ("CLASH", "clash.md"), ("EMPTY", "blank.md")):
        check("%s is named %s" % (note, status),
              any(x.startswith(status) and note in x for x in out.splitlines()), out)
    check("a curated project is skipped out loud", "skip      -other" in out
          and "owned.md" not in out, out)

    rc, out = harvest("--apply")
    check("apply exits 2 while parked copies wait", rc == 2 and "4 note(s) brought home" in out, out)
    check("the stray is copied byte for byte",
          read(home, "stray.md") == read(mem("-app-try1"), "stray.md"))
    check("the home note is not overwritten", read(home, "deploy.md") == b"home version\n")
    parked = sorted(f for f in os.listdir(home) if ".from-" in f)
    check("both sides of a clash and the different namesake are parked", len(parked) == 3, parked)
    archive = read(home, "MEMORY-archive.md").decode("utf-8")
    check("each arrival gets a pointer with its own description",
          "- [Stray](stray.md) — found elsewhere" in archive
          and all("(%s)" % p in archive for p in parked), archive)
    check("the originals stay", read(mem("-app-try2"), "clash.md") == b"refutation\n"
          and "_harvested.json" not in os.listdir(mem("-app-try2")))

    state = {f: read(home, f) for f in os.listdir(home)}
    rc, out = harvest("--apply")
    check("a second run changes nothing and still says copies wait", rc == 2 and "PARKED" in out
          and state == {f: read(home, f) for f in os.listdir(home)}, out)

    # Your verdict: the parked files are merged and deleted, one arrival is edited.
    for f in parked:
        os.remove(os.path.join(home, f))
    write(home, "stray.md", "rewritten at home\n")
    rc, out = harvest("--apply")
    check("resolved copies do not come back", rc == 0 and "CARRIED" in out
          and not [f for f in os.listdir(home) if ".from-" in f]
          and read(home, "stray.md") == b"rewritten at home\n", out)
    rc, out = harvest("--recarry")
    check("--recarry offers them again", rc == 2 and "DIFFERENT" in out, out)
    write(mem("-app-try1"), "stray.md", "the source moved on\n")
    rc, out = harvest()
    check("a newer version of the source is news", rc == 2 and "DIFFERENT -app-try1/stray.md" in out, out)

    rc, out = harvest("--from=-oth*")
    check("--from lets a curated project through", "NEW       -other/owned.md" in out, out)
    if os.name != "nt" and os.geteuid() != 0:
        archive_path = os.path.join(home, "MEMORY-archive.md")
        os.chmod(archive_path, 0o444)
        rc, out = harvest("--from=-oth*", "--apply")
        os.chmod(archive_path, 0o644)
        check("a pointer that could not be written is an error that names the fix",
              rc == 1 and "memory_orphan_cover.py" in out, out)
    if os.name != "nt" and os.geteuid() != 0:
        # One locked note and one locked folder: both are named, the readable note still arrives.
        write(mem("-lock-a"), "shut.md", "locked\n")
        write(mem("-lock-a"), "open.md", "readable\n")
        write(mem("-lock-b"), "x.md", "in a locked folder\n")
        os.chmod(os.path.join(mem("-lock-a"), "shut.md"), 0)
        write(mem("-lock-c"), "y.md", "the project folder itself is locked\n")
        os.chmod(mem("-lock-b"), 0)
        os.chmod(os.path.dirname(mem("-lock-c")), 0)
        rc, out = harvest("--from=-lock*", "--apply")
        os.chmod(os.path.join(mem("-lock-a"), "shut.md"), 0o644)
        os.chmod(mem("-lock-b"), 0o755)
        os.chmod(os.path.dirname(mem("-lock-c")), 0o755)
        check("what cannot be read is named and does not stop the rest",
              rc == 1 and "shut.md" in out and "-lock-b" in out and "-lock-c" in out
              and os.path.exists(os.path.join(home, "open.md")), out)
    write(home, "_harvested.json", "{broken")
    rc, out = harvest("--apply")
    check("a damaged ledger stops the run", rc == 1 and "_harvested.json" in out, out)
    rc, out = run("memory_harvest.py", "--root", root, "--home", "nope", **env)
    check("an unknown home is an error", rc == 1 and "no memory folder" in out, out)
finish()
