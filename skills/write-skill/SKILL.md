---
name: write-skill
description: Write or revise a skill from its job and the owner's words. Every sentence is ruled teach, check or drop; the teach rules become the new SKILL.md, the check rules its check script. Use whenever a skill is created or changed.
arguments: [sources, out]
metadata: {starts: tools/call_skill.py}
---

# Write skill

Run `${CLAUDE_SKILL_DIR}/../../tools/call_skill.py ${CLAUDE_SKILL_DIR} sources=<folder> out=<folder>`, wait for it to finish, which takes several minutes, then reply with what it prints.

- `sources`: a folder holding `job.md`, what the skill does and when it is used, and the owner's words about it in any other `.md` file.
- `out`: the skill's folder in its plugin, `<plugin>/skills/<name>`. To revise a skill, give the folder that holds it.
