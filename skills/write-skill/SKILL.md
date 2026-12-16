---
name: write-skill
description: Write a skill from the owner's words, or rewrite an old skill from itself, with or without words to change it. Every sentence, and every rule an old script enforces, is ruled teach, check or drop; the teach rules become the new SKILL.md, the check rules its check script. Use whenever a skill is created or changed.
arguments: [out, sources]
metadata: {starts: tools/call_skill.py}
---

# Write skill

Run `${CLAUDE_SKILL_DIR}/../../tools/call_skill.py ${CLAUDE_SKILL_DIR} out=<folder> [sources=<folder>]` in the background, wait for it to finish, which takes several minutes, and longer for a long old skill, then reply with what it prints.

- `out`: the skill's folder in its plugin, `<plugin>/skills/<name>`. To rewrite a skill, give the folder that holds it.
- `sources`: the working folder, with the owner's words in any `.md` or `.txt` file: for a new skill, what it does and when it is used; for an old one, what to change, when there is anything. Leave it out when the caller names none: it is then `<plugin>/.sources/<name>`.
