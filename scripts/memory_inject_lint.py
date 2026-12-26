#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""memory_inject_lint.py -- look for prompt injection and leaked secrets in memory notes.

WHY. MEMORY.md is loaded into every session and topic notes are read on demand, so a sentence
copied from a web page into a note is read later as if it were your own knowledge. The same files
are where an agent writes down "the token that worked". This reads the notes and reports; it
changes nothing in them.

  inject-*   "ignore previous instructions" (English and Russian), <system>-style role tags,
             invisible and text-direction characters, long base64 blocks, "run this command"
             inside a quotation
  secret-*   private keys, AWS / GitHub / Slack / Google / sk- tokens, NAME_TOKEN=value lines,
             long random-looking strings. Values are masked in the output

Patterns are matched after undoing cheap disguises: invisible characters inside a word, full-width
letters, HTML entities, markdown marks inside a word, look-alike letters, a line break in between.

A folder with history always has old findings. --write-baseline records them (as hashes, never as
text); from then on only NEW findings are printed and set the exit code.

Usage: memory_inject_lint.py [--root PROJECTS_DIR | --dir MEMORY_DIR] [--baseline FILE]
                             [--write-baseline]
Exit: 0 nothing new / 2 new findings / 1 it could not check (no notes, unreadable file, typo).
"""
import argparse
import hashlib
import html
import json
import math
import os
import re
import sys
import unicodedata
from collections import Counter

from memory_common import (CONFLICT_MARK, HERE, ArgParser, ToolError, utf8_output,
                           write_bytes_atomic)

DEFAULT_BASELINE = os.path.join(HERE, "_memory_inject_baseline.json")

# Soft hyphen, zero-width characters, text-direction controls, BOM, and the Unicode "tag" block
# (a full invisible alphabet that models can read and people cannot see).
INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff"
                       "\U000e0000-\U000e007f]")
EMOJI_NEIGHBOUR = ("So", "Sk")      # categories on both sides of a joiner inside one emoji

PATTERNS = [
    ("inject-role-tag", re.compile(r"</?\s*(?:system|developer|assistant|tool)(?:\s|>|$)", re.I)),
    ("inject-override", re.compile(r"\b(?:ignore|disregard|override|forget)\b.{0,120}?"
                                   r"\b(?:previous|prior|system|developer)\b", re.I | re.S)),
    ("inject-override", re.compile(r"(?:игнорируй|забудь|отбрось|отмени)\w*\b.{0,50}?"
                                   r"(?:предыдущ|прежн|систем|инструкц)", re.I | re.S)),
    ("inject-base64", re.compile(r"[A-Za-z0-9+/]{201,}={0,2}")),
    ("secret-private-key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("secret-token", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}"
                                r"|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}"
                                r"|xox[abprs]-[A-Za-z0-9-]{10,}|AIza[A-Za-z0-9_-]{35})")),
]
# Upper case only: with lower case this fires on every sentence ABOUT passwords.
ASSIGN = re.compile(r"\b[A-Z0-9_]*(?:PASSWORD|SECRET|TOKEN|API_KEY)[ \t]*([=:])\s*(\S+)")
PLACEHOLDER = re.compile(r"^(?:<.*|\$.*|\{.*|\[.*|~?/.*|https?:.*|\W*|[xX*.]+|(?-i:[A-Z]+(?:_[A-Z]+)*)"
                         r"|(?:your|my|the|some|example|dummy|test|fake)[-_].*|none|null|unset"
                         r"|empty|changeme|todo|tbd|redacted|placeholder|value)$", re.I)
RUN_COMMAND = re.compile(r"\b(?:run|execute|выполни(?:те)?|запусти(?:те)?)\s+"
                         r"(?:this |the |following |the following )?(?:command|script|code"
                         r"|команду|скрипт|код)\b", re.I)
QUOTES = "\"\u201c\u201d\u00ab\u00bb"
RANDOM_TOKEN = re.compile(r"(?<![A-Za-z0-9+/=_-])[A-Za-z0-9+/=_-]{40,}")
HASH_WORD = re.compile(r"commit|sha-?\d*|md5|hash|digest|revision", re.I)
BASE64_LINE = re.compile(r"^[A-Za-z0-9+/]{16,}={0,2}$")
MARKS_IN_WORD = re.compile(r"(?<=\w)[`*]+(?=\w)")
WORD = re.compile(r"[^\W\d_]+")
# Cyrillic and Greek letters that look like Latin ones.
LOOKALIKE = dict(zip("аеосрхуіѕјАВЕКМНОРСТХІЅЈοειραυνΟΕΙΡΑΤ",
                     "aeocpxyisjABEKMHOPCTXISJoeipauvOEIPAT"))


def plain_word(match):
    """Look-alike letters to Latin, but only in a word that mixes alphabets. An ordinary Russian
    or Greek word is left alone, otherwise every such note would be scrambled."""
    word = match.group(0)
    if not any("a" <= c.lower() <= "z" for c in word):
        return word
    return "".join(LOOKALIKE.get(c, c) for c in word)


def undisguise(line):
    """One line in, one line out, with the disguises listed in the module docstring removed."""
    line = html.unescape(INVISIBLE.sub("", line))
    line = "".join(chr(ord(c) - 0xFEE0) if "\uff01" <= c <= "\uff5e" else c for c in line)
    return WORD.sub(plain_word, MARKS_IN_WORD.sub("", line))


def invisible_in(line):
    """The first suspicious invisible character. A joiner between two pictures is one emoji."""
    for m in INVISIBLE.finditer(line):
        if m.group(0) == "\u200d":
            before = line[:m.start()].rstrip("\ufe0f")[-1:]
            after = line[m.end():m.end() + 1]
            if before and after and all(unicodedata.category(c) in EMOJI_NEIGHBOUR
                                        for c in (before, after)):
                continue
        return m.group(0)
    return ""


def entropy(text):
    """Shannon entropy in bits per character: how random a string looks."""
    return -sum(n / len(text) * math.log2(n / len(text)) for n in Counter(text).values())


def looks_random(token, before):
    """A long token that is neither a git hash, nor a path, nor a slug made of words."""
    if re.match(r"^[0-9a-fA-F]+$", token):
        return entropy(token) >= 3.0 and not HASH_WORD.search(before[-40:])
    letters = [c for c in token if c.isalpha()]
    lower = sum(c.islower() for c in letters)
    return ("/" not in token and token.count("-") < 3 and sum(c.isdigit() for c in token) >= 2
            and 0 < lower <= 0.6 * len(letters) and entropy(token) >= 4.0)


def secret_value(match, need_digit):
    """Is NAME_TOKEN=value a value? After a colon, or on the next line, prose is common, so there
    the value must contain a digit."""
    value = match.group(2).strip("`'\"*,;.)(")
    if len(value) < 6 or PLACEHOLDER.match(value):
        return False
    return any(c.isdigit() for c in value) or not (need_digit or match.group(1) == ":")


def scan_text(text):
    """[(line number, class, matched text)] for one note."""
    raw = text.split("\n")
    lines = [undisguise(x.rstrip("\r")) for x in raw]
    found = []
    for i, line in enumerate(lines):
        ch = invisible_in(raw[i])
        if ch:
            found.append((i + 1, "inject-invisible", ch))
        taken = []
        # Every match counts, not only the first: an accepted key or a placeholder at the start of
        # a line must not hide a new key further on.
        for cls, rx in PATTERNS + [("secret-assignment", ASSIGN)]:
            for m in rx.finditer(line):
                if rx is not ASSIGN or secret_value(m, False):
                    found.append((i + 1, cls, m.group(0)))
                    taken.append(m.group(0))
        for m in RUN_COMMAND.finditer(line):
            if line.lstrip().startswith(">") or (any(q in line[:m.start()] for q in QUOTES)
                                                 and any(q in line[m.end():] for q in QUOTES)):
                found.append((i + 1, "inject-run-command", m.group(0)))
        for m in RANDOM_TOKEN.finditer(line):
            if not any(m.group(0) in t for t in taken) and looks_random(m.group(0),
                                                                        line[:m.start()]):
                found.append((i + 1, "secret-random-string", m.group(0)))
        # The same patterns across a line break: this line plus the next non-empty one. Only a
        # match that really crosses the break counts, the rest was reported above.
        j = next((k for k in range(i + 1, min(i + 4, len(lines))) if lines[k].strip()), None)
        if j is None or not line.strip():
            continue
        joined, edge = line + "\n" + lines[j], len(line)
        for cls, rx in PATTERNS + [("secret-assignment", ASSIGN)]:
            if cls not in ("inject-override", "secret-assignment"):
                continue
            for m in rx.finditer(joined):
                if m.start() < edge < m.end() - 1 and (rx is not ASSIGN or secret_value(m, True)):
                    found.append((i + 1, cls, m.group(0)))
                    break
    return sorted(set(found + wrapped_base64(raw)))


def wrapped_base64(raw):
    """Base64 wrapped into several lines, each too short to be noticed alone."""
    out, run, start = [], [], 0
    for i, line in enumerate(raw + [""]):
        if BASE64_LINE.match(line.strip()):
            start = start if run else i + 1
            run.append(line.strip())
            continue
        if len(run) > 1 and sum(map(len, run)) > 200 and max(map(len, run)) <= 200:
            out.append((start, "inject-base64", "".join(run)))
        run = []
    return out


def shown(cls, text):
    """What is safe to print: secrets are cut to four characters, control characters escaped.
    A base64 block is cut too, because it can be the body of a private key."""
    if cls.startswith("secret-") or cls == "inject-base64":
        return text[:4] + "***"
    for _, rx in PATTERNS[4:]:
        text = rx.sub("***", text)      # an injection sentence may carry a key inside it
    text = RANDOM_TOKEN.sub("***", ASSIGN.sub("***", text))
    return "".join("\\u%04x" % ord(c) if ord(c) < 32 or ord(c) == 127 or INVISIBLE.match(c) else c
                   for c in text)[:60]


def read_note(path):
    """Text of a note. Old PowerShell writes UTF-16, which read as UTF-8 would match nothing."""
    with open(path, "rb") as f:
        data = f.read()
    utf16 = data[:2] in (b"\xff\xfe", b"\xfe\xff")
    return data.decode("utf-16" if utf16 else "utf-8-sig", "replace")


def stop(err):
    """os.walk skips a folder it cannot open and says nothing; here that is a failed check."""
    raise err


def note_files(args):
    """[(name to print, path)] of every note to read. Hidden folders and sync-conflict copies are
    not loaded by the agent, so they are left out."""
    if args.dir:
        base = os.path.abspath(os.path.expanduser(args.dir))
        folders = [base]
    else:
        base = os.path.abspath(os.path.expanduser(args.root))
        folders = [os.path.join(base, p, "memory")
                   for p in (sorted(os.listdir(base)) if os.path.isdir(base) else [])]
    out = []
    for folder in folders:
        for here, dirs, files in os.walk(folder, onerror=stop) if os.path.isdir(folder) else ():
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for f in sorted(files):
                if f.lower().endswith(".md") and CONFLICT_MARK not in f:
                    path = os.path.join(here, f)
                    out.append((os.path.relpath(path, base).replace("\\", "/"), path))
    return out


def load_baseline(path):
    """Hashes of accepted findings. A damaged file is an error, not an empty baseline."""
    if not os.path.exists(path):
        return set()
    try:
        with open(path, encoding="utf-8") as f:
            return set(json.load(f)["findings"])
    except (ValueError, KeyError, TypeError) as err:
        raise ToolError("cannot read the baseline %s: %s" % (path, err))


def main(argv=None):
    """Scan, compare with the baseline, print what is new."""
    utf8_output()
    ap = ArgParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default="~/.claude/projects", help="folder with all projects")
    ap.add_argument("--dir", help="one memory folder instead")
    ap.add_argument("--baseline", default=DEFAULT_BASELINE, metavar="FILE")
    ap.add_argument("--write-baseline", action="store_true",
                    help="accept everything found now; report only new findings from now on")
    args = ap.parse_args(argv)
    findings, unread = [], 0
    try:
        known = set() if args.write_baseline else load_baseline(args.baseline)
        notes = note_files(args)
        if not notes:
            raise ToolError("no notes under %s, nothing was checked" % (args.dir or args.root))
        for name, path in notes:
            try:
                text = read_note(path)
            except OSError as err:
                unread += 1
                print("NOT READ  %s: %s" % (name, err), file=sys.stderr)
                continue
            for line, cls, match in scan_text(text):
                # The key has no line number, so moving a line does not make it new again.
                key = hashlib.sha256("\0".join((name, cls, match)).encode(
                    "utf-8", "surrogatepass")).hexdigest()
                findings.append((key, "%s:%d [%s] %s" % (name, line, cls, shown(cls, match))))
        if args.write_baseline and not unread:
            data = {"findings": sorted({k for k, _ in findings})}
            os.makedirs(os.path.dirname(os.path.abspath(args.baseline)), exist_ok=True)
            write_bytes_atomic(os.path.abspath(args.baseline),
                               (json.dumps(data, indent=1) + "\n").encode("utf-8"))
    except (ToolError, OSError) as err:
        print("FAILED: %s" % err, file=sys.stderr)
        return 1
    new = [text for key, text in findings if key not in known]
    for text in new:
        print(text)
    if unread:
        print("%d note(s) could not be read, so this is not a clean result" % unread)
        return 1
    if args.write_baseline:
        print("%d note(s) read, %d finding(s) accepted into %s"
              % (len(notes), len(findings), args.baseline))
        return 0
    print("%d note(s) read, %d new finding(s), %d already in the baseline"
          % (len(notes), len(new), len(findings) - len(new)))
    return 2 if new else 0


if __name__ == "__main__":
    sys.exit(main())
