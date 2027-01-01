#!/usr/bin/env python3
"""SessionStart hook: a short rule that keeps Claude's own output small. SHORT_OUTPUT=off turns it off.

Output is the most expensive kind of token and no hook can shrink it afterwards, so the rule has to be there before the
work starts. Not on resume: the conversation that comes back already contains it. Codex and Grok Build run these hooks
too, but there it has not been measured."""
import json
import os
import sys

RULE = """Your own output is the most expensive part of this session. Keep it small without doing less:
- Change a file by writing only the lines that change. Write a whole file again only if most of it changes.
- Put a script you will need again into a file and run that. Do not write out code or text again that is already above.
- Final answer: the result and the key points. No introduction, no closing summary, nothing said twice. The same goes for
  text you write into files.
Never skip a check or a part of the task to save output, and never leave out a warning or what is still unchecked."""

if __name__ == "__main__":
    try:
        source = json.load(sys.stdin).get("source")
    except (ValueError, AttributeError):
        source = None
    if source != "resume" and os.environ.get("SHORT_OUTPUT") != "off" and not {"PLUGIN_ROOT", "GROK_PLUGIN_ROOT"} & set(os.environ):
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": RULE}}))
