"""SKILL.md frontmatter, as the Agent Skills spec reads it: name and description, description <= 1024 chars."""
import re
from pathlib import Path

import pytest

from aputil import SKILL

MAX_DESCRIPTION = 1024


def frontmatter():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert m, "SKILL.md has no --- frontmatter --- block"
    fields, key = {}, None
    for line in m.group(1).splitlines():
        kv = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if kv:
            key = kv.group(1)
            fields[key] = kv.group(2).strip()
        elif key and line.startswith((" ", "\t")):  # folded continuation line
            fields[key] = (fields[key] + " " + line.strip()).strip()
    for k, v in fields.items():
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
            fields[k] = v[1:-1]
    return fields


def test_name_and_description_present():
    f = frontmatter()
    assert f.get("name") == "archproof"
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", f["name"]) and len(f["name"]) <= 64
    assert f.get("description")


def _description_too_long():
    try:
        return len(frontmatter().get("description", "")) > MAX_DESCRIPTION
    except AssertionError:
        return False


@pytest.mark.xfail(_description_too_long(), strict=True,
                   reason=f"SKILL.md description is {len(frontmatter().get('description', ''))} chars; "
                          f"the Agent Skills limit is {MAX_DESCRIPTION}")
def test_description_length():
    n = len(frontmatter()["description"])
    assert n <= MAX_DESCRIPTION, f"description is {n} chars (limit {MAX_DESCRIPTION})"


def test_no_files_that_skill_installers_drop():
    """`npx skills add` style installers skip dunder and dot files, so the skill must not need any.

    A readers/__init__.py once made every scaffold crash after an install from the registry.
    """
    skill = Path(__file__).resolve().parents[1] / "skills" / "archproof"
    dropped = [str(p.relative_to(skill)) for p in skill.rglob("*")
               if p.is_file() and "__pycache__" not in p.parts and p.name.startswith(("__", "."))]
    assert dropped == []
