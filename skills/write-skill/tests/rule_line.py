# Copyright 2026 Bold Minds
"""What the tests of write-skill's checks share: the line a check prints for a broken rule."""

import json
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
RULES = {rule["id"]: rule for rule in json.loads((SKILL / "rules.json").read_text(encoding="utf-8"))}


def line(broken: str) -> str:
    """Write the line of a broken rule, given as `<rule> <where>`, with what rules.json says of it and its fix."""
    rule = RULES[broken.split(maxsplit=1)[0]]
    return f"{broken}: {rule['rule']}. Fix: {rule['fix']}\n"
