#!/usr/bin/env python3
"""Checks a clone of claude-handoff before a pull request: check-plugin.py [folder]. No network, no model."""
import ast
import json
import os
import re
import subprocess
import sys

PRIVATE = re.compile(r"/Users/(?!(?:someone|Shared)\b)[\w.-]+/|/home/(?!someone\b)[\w.-]+/|[\w.+-]+@(?!users\.noreply\.github\.com|anthropic\.com|"
                     r"example\.(?:com|org))[\w-]+\.(?:com|net|org|io|kr)\b|\bgh[pousr]_\w{20,}|\bsk-[\w-]{20,}|\beyJ[\w-]{20,}")


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout


def main():
    os.chdir(sys.argv[1] if len(sys.argv) > 1 else ".")
    plugin, bad, versions = "plugins/save-my-tokens/", [], {}
    files = [f for f in git("ls-files", "-co", "--exclude-standard").splitlines() if os.path.isfile(f)]
    if plugin + "README.md" not in files:
        sys.exit("not a clone of claude-handoff: run it in the top folder of one")
    for f in files:
        try:
            text = open(f, encoding="utf-8").read()
        except UnicodeDecodeError:
            continue
        try:
            if f.endswith(".py"):
                ast.parse(text)
            elif f.endswith(".json"):
                data = json.loads(text)
                if f.endswith("/plugin.json"):
                    versions[f] = data.get("version")
            elif f.endswith(".sh"):
                p = subprocess.run(["bash", "-n", f], capture_output=True, text=True)
                if p.returncode:
                    bad.append(p.stderr.strip())
        except (SyntaxError, ValueError) as e:
            bad.append(f"{f}: {e}")
    if open("README.md", encoding="utf-8").read() != open(plugin + "README.md", encoding="utf-8").read():
        bad.append(f"README.md and {plugin}README.md differ: they must be the same")
    if len(set(versions.values())) != 1:
        bad.append(f"versions differ: {versions}")
    base = next((b for b in ("upstream/main", "origin/main") if git("rev-parse", "-q", "--verify", b)), "HEAD")
    added = git("diff", "-U0", base).splitlines()
    for f in git("ls-files", "-o", "--exclude-standard").splitlines():
        try:
            added += [f"+++ b/{f}", *("+" + line for line in open(f, encoding="utf-8").read().splitlines())]
        except (UnicodeDecodeError, OSError):
            pass
    where = ""
    for line in added:
        if line.startswith("+++ "):
            where = line[6:]
        elif line.startswith("+") and PRIVATE.search(line):
            bad.append(f"{where}: looks private (path, mail address or key): {PRIVATE.search(line)[0][:12]}…")
    print("\n".join(bad) if bad else f"ok: {len(files)} files, version {next(iter(versions.values()))}, compared with {base}")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
