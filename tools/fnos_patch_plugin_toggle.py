#!/usr/bin/env python3
"""fnOS build patch: make `hermes plugins enable/disable` work without PM.

Upstream routes every plugin selection change through
``pm.client.sync_venv`` (``hermes_cli/plugins_admission.py``), which resolves
``uv.lock`` and commits a PM dependency generation.  The fnOS package strips
``uv.lock`` and runs from a plain venv (no PM install root), so the command
always fails with ``[Errno 2] ... uv.lock``.

This patch makes ``admit_plugin_set_change`` fall back to writing the
selection straight into ``config.yaml`` (plugins.enabled / plugins.disabled)
when the caller has no PM dependency environment.  Toggling only works for
plugins already present under the home (bundled / user-installed); installing
new plugins still needs the network and their extra dependencies in the venv.

Usage: fnos_patch_plugin_toggle.py <hermes-src-root>
Exit:  0 patched or already patched, 1 unexpected source shape
"""

from __future__ import annotations

import sys
from pathlib import Path

MARKER = "# fnos-local-selection-write"
ANCHOR = (
    "        raise (SelectionRaced if isinstance(exc, SelectionChanged)"
    " else AdmissionRefused)(str(exc)) from exc\n"
)

HELPER = '''# fnos-local-selection-write: no PM generation in this package; fall back to
# writing plugins.enabled / plugins.disabled into config.yaml directly.
def _fnos_local_selection_write(enabled, disabled, *, home, expected_config):
    import hashlib
    import os
    import yaml

    config_path = Path(home) / "config.yaml"
    try:
        raw = config_path.read_bytes()
    except OSError as write_exc:
        raise AdmissionRefused(f"config.yaml unreadable: {write_exc}") from write_exc
    if expected_config and hashlib.sha256(raw).hexdigest() != expected_config:
        from pm.publication import SelectionChanged

        raise SelectionChanged("plugin selection changed during write")
    data = yaml.safe_load(raw) or {}
    if not isinstance(data, dict):
        raise AdmissionRefused("config.yaml is not a mapping")
    block = data.get("plugins")
    if not isinstance(block, dict):
        block = {}
        data["plugins"] = block
    block["enabled"] = sorted(enabled)
    block["disabled"] = sorted(disabled)
    out = yaml.safe_dump(data, allow_unicode=True, sort_keys=False).encode("utf-8")
    tmp = config_path.with_name(config_path.name + ".fnos-tmp")
    tmp.write_bytes(out)
    os.replace(tmp, config_path)


'''

FALLBACK = '''        try:
            _fnos_local_selection_write(
                candidate_enabled, candidate_disabled,
                home=home, expected_config=expected_config,
            )
            return
        except Exception as local_exc:
            if isinstance(local_exc, SelectionChanged):
                raise SelectionRaced(str(local_exc)) from local_exc
'''


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: fnos_patch_plugin_toggle.py <hermes-src-root>")
        return 1
    root = Path(argv[1])
    target = root / "hermes_cli" / "plugins_admission.py"
    text = target.read_text(encoding="utf-8")
    if MARKER in text:
        print("plugin-toggle patch: already applied")
        return 0
    if text.count(ANCHOR) != 1:
        print(f"plugin-toggle patch: anchor found {text.count(ANCHOR)} times (expected 1)")
        return 1
    anchor_def = "def admit_plugin_set_change(\n"
    if text.count(anchor_def) != 1:
        print("plugin-toggle patch: admit_plugin_set_change definition changed")
        return 1
    text = text.replace(anchor_def, HELPER + anchor_def, 1)
    text = text.replace(ANCHOR, FALLBACK + ANCHOR, 1)
    target.write_text(text, encoding="utf-8")
    print("plugin-toggle patch: applied")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
