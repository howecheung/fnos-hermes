#!/usr/bin/env python3
"""Enable bundled messaging plugins in a Hermes config.yaml (fnOS installer).

Hermes 1.0 moved Feishu/Weixin out of core into catalog plugins. The packaged
build ships those plugin trees and records them in ``plugins.enabled`` so the
gateway loads them without any network fetch. ``hermes plugins enable`` is not
an option here: it routes through the PM venv sync, which needs ``uv.lock``
resolution against the network and hangs on this install.

The edit is text-level (comments and formatting survive), then re-parsed to
prove the result is valid YAML containing the requested names. If the text edit
cannot produce that, the file is dumped through PyYAML instead (comments lost,
original kept as ``config.yaml.bak-<ts>``). The user's ``plugins.disabled``
wins: a plugin listed there is never re-enabled.

Usage: fnos_enable_plugins.py <config.yaml> <name> [<name> ...]
Exit:  0 ok (or nothing to do), 1 could not write a valid config
"""

from __future__ import annotations

import datetime
import os
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML ships with the venv
    yaml = None

MINIMAL = "plugins:\n  enabled:\n{items}  disabled: []\n"


def _dump(obj) -> str:
    assert yaml is not None
    return yaml.safe_dump(obj, allow_unicode=True, sort_keys=False)


def _load(text):
    return yaml.safe_load(text) if yaml is not None else None


def _plugin_lists(cfg) -> tuple[list, list]:
    block = (cfg or {}).get("plugins")
    if not isinstance(block, dict):
        return [], []
    enabled = block.get("enabled") or []
    disabled = block.get("disabled") or []
    if not isinstance(enabled, list):
        enabled = []
    if not isinstance(disabled, list):
        disabled = []
    return [str(x) for x in enabled], [str(x) for x in disabled]


def _text_insert(text: str, names: list[str]) -> str:
    """Insert *names* under the top-level ``plugins.enabled`` list, keeping text."""
    lines = text.splitlines(keepends=True)

    # 1. locate the top-level plugins: block
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^plugins:\s*(#.*)?$", line):
            start = i
            break
    if start is None:  # no plugins block at all -> append one
        tail = "" if text.endswith("\n") else "\n"
        return text + tail + "plugins:\n  enabled:\n" + "".join(
            "    - {}\n".format(n) for n in names
        ) + "  disabled: []\n"

    end = len(lines)
    for j in range(start + 1, len(lines)):
        line = lines[j]
        if line.strip() and not line[0].isspace() and not line.lstrip().startswith("#"):
            end = j
            break

    # 2. find enabled: inside the block
    rel = None
    for j in range(start + 1, end):
        if re.match(r"^  enabled:\s*", lines[j]):
            rel = j
            break

    if rel is None:  # plugins block without an enabled key
        block = "  enabled:\n" + "".join("    - {}\n".format(n) for n in names)
        lines.insert(start + 1, block)
        return "".join(lines)

    value = lines[rel].split(":", 1)[1].strip()
    if value.startswith("[") and value.endswith("]"):
        existing = [v.strip().strip("'\"") for v in value[1:-1].split(",") if v.strip()]
        merged = existing + [n for n in names if n not in existing]
        lines[rel] = "  enabled:\n" + "".join("    - {}\n".format(n) for n in merged)
        return "".join(lines)

    # block sequence: append after its last item
    last_item = rel
    for j in range(rel + 1, end):
        stripped = lines[j].strip()
        if not stripped:
            continue
        if re.match(r"^    - ", lines[j]) or lines[j].startswith("      "):
            last_item = j
            continue
        break
    addition = ["    - {}\n".format(n) for n in names]
    return "".join(lines[: last_item + 1] + addition + lines[last_item + 1 :])


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print("usage: fnos_enable_plugins.py <config.yaml> <name> [<name> ...]")
        return 1
    cfg_path = Path(argv[1])
    wanted = [a.strip() for a in argv[2:] if a.strip()]

    if not cfg_path.exists():
        cfg_path.write_text(
            MINIMAL.format(items="".join("    - {}\n".format(n) for n in wanted)),
            encoding="utf-8",
        )
        print("wrote new config.yaml with plugins.enabled: " + ", ".join(wanted))
        return 0

    original = cfg_path.read_text(encoding="utf-8")
    enabled, disabled = _plugin_lists(_load(original))
    names = [n for n in wanted if n not in disabled and n not in enabled]
    if not names:
        print("plugins.enabled already covers " + ", ".join(wanted) + " (or user disabled them)")
        return 0

    try:
        candidate = _text_insert(original, names)
        parsed = _load(candidate)
        have_enabled, have_disabled = _plugin_lists(parsed)
        ok = all(n in have_enabled for n in names) and not (set(names) & set(have_disabled))
        if ok and parsed.get("plugins") is not None:
            cfg_path.write_text(candidate, encoding="utf-8")
            print("plugins.enabled += " + ", ".join(names))
            return 0
    except Exception as exc:  # noqa: BLE001 - fall through to the YAML rewrite
        print("text edit rejected: {}".format(exc))

    if yaml is None:
        print("cannot rewrite config.yaml: PyYAML missing and the text edit failed")
        return 1

    stamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
    backup = cfg_path.with_name(cfg_path.name + ".bak-" + stamp)
    backup.write_text(original, encoding="utf-8")
    cfg = _load(original) or {}
    assert isinstance(cfg, dict)
    block = cfg.setdefault("plugins", {})
    block["enabled"] = list(dict.fromkeys((block.get("enabled") or []) + names))
    block.setdefault("disabled", block.get("disabled") or [])
    cfg_path.write_text(_dump(cfg), encoding="utf-8")
    print(
        "rewrote config.yaml through YAML (comments lost) + {}, enabled: {}".format(
            backup.name, ", ".join(names)
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
