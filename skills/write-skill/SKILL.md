---
name: write-skill
description: Writes a new skill from the owner's words, or rewrites an existing skill from its own files, with or without the owner's words on what to change. Every sentence, and every rule an old script enforces, is sorted into teach, check or drop; the teach rules become the new SKILL.md and the check rules become its check script. Use it whenever a skill is created or changed.
arguments: [out, sources]
metadata: {starts: tools/call_skill.py}
---

# Write skill

Run `${CLAUDE_SKILL_DIR}/../../tools/call_skill.py ${CLAUDE_SKILL_DIR} out=<folder> [sources=<folder>]` in the background and wait for it to finish. It takes several minutes, and longer when the old skill is long. Then reply with what it prints. If the run revised a skill, add the path of `changes.md` in the working folder, which says what each of the owner's notes changed.

- `out`: the skill's folder inside its plugin, `<plugin>/skills/<name>`. To rewrite a skill, give the folder it is in.
- `sources`: the working folder. The owner's words go in any `.md` or `.txt` file there: for a new skill, what it does and when it's used; for an existing one, what to change, if anything. Transcripts or outputs from real runs in which a model got the work wrong can go in a `failures` folder inside it. If the caller doesn't name a folder, leave it out, and the run uses `<plugin>/.sources/<name>`.
