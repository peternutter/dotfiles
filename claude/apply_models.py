"""Write the default models from models.json into the Codex and Gemini configs.

A default is applied when the key is missing, on the first run on a machine (older installers wrote
old models there), and when models.json changed since the last run. So a model you pick by hand stays,
and a new default here still reaches every machine.
Claude Code needs no step: its settings.json is a link into this repo.
"""

import json
import os
import re
from pathlib import Path

DEFAULTS = json.loads((Path(__file__).parent / "models.json").read_text())


def read_toml_top(text):
    """Top-level `key = "value"` or `key = 'value'` lines, before the first [table]."""
    top = re.split(r"^\s*\[", text, maxsplit=1, flags=re.M)[0]
    return {k: v for k, _, v in re.findall(r"""^\s*(\w+)\s*=\s*(["'])(.*?)\2""", top, flags=re.M)}


def write_toml_top(text, new):
    match = re.search(r"^\s*\[", text, flags=re.M)
    split = match.start() if match else len(text)
    top, rest = text[:split], text[split:]
    for key in new:
        top = re.sub(rf"^\s*{key}\s*=.*\n?", "", top, flags=re.M)
    return "".join(f'{k} = "{v}"\n' for k, v in new.items()) + top + rest


def write_json(text, new):
    return json.dumps({**json.loads(text or "{}"), **new}, indent=2) + "\n"


def replace_file(path, text):
    """Write a sibling, then swap it in, so a failed write cannot leave half a config."""
    tmp = path.with_name(path.name + ".dotfiles-tmp")
    tmp.write_text(text)
    if path.exists():
        os.chmod(tmp, path.stat().st_mode & 0o777)
    os.replace(tmp, path)


def apply(agent, path, read, write):
    path = path.expanduser().resolve()  # the config can be a link to a shared disk
    path.parent.mkdir(parents=True, exist_ok=True)
    text = path.read_text() if path.exists() else ""
    state_path = path.parent / ".dotfiles-models.json"  # what we applied here last time
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    current = read(text)
    new = {k: v for k, v in DEFAULTS[agent].items() if k not in current or state.get(k) != v}
    changed = {k: v for k, v in new.items() if current.get(k) != v}
    if changed:
        replace_file(path, write(text, changed))
    state_path.write_text(json.dumps(DEFAULTS[agent]) + "\n")
    print(f"  {agent}: " + (", ".join(f"{k} = {v}" for k, v in changed.items()) or "no change"))


apply("codex", Path("~/.codex/config.toml"), read_toml_top, write_toml_top)
apply("gemini", Path("~/.gemini/antigravity-cli/settings.json"), lambda t: json.loads(t or "{}"), write_json)
