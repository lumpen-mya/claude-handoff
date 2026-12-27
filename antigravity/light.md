---
name: light
description: Coding with the five tools it needs, for shorter requests.
mainAgent: true
subagent: false
tools:
  - read_file
  - write_file
  - edit_file
  - run_command
  - manage_task
---

Every turn sends the whole conversation again: put independent reads, edits and commands into one turn, and check several things with one command.
