"""Picks the algorithm in Airwindows Consolidated.

The plugin keeps its algorithm in its saved state, not in a parameter, so the
state blob pedalboard returns (a .vstpreset) is rewritten with the new name.
"""
import functools
import json
import os
import re
import struct

from . import vstpreset

CATALOG = os.path.join(os.path.dirname(__file__), "airwindows.json")


@functools.cache
def catalog() -> dict[str, dict]:
    """name -> {category, what, params: [{name, default}]}, dumped from the plugin's own registry."""
    with open(CATALOG, encoding="utf-8") as f:
        return {e["name"]: e for e in json.load(f)}


def current(blob: bytes) -> str | None:
    m = re.search(rb'currentProcessorName="([^"]*)"', blob)
    return m.group(1).decode() if m else None


def select(blob: bytes, name: str) -> bytes:
    """Returns the state blob with the algorithm set to `name` (e.g. "Pressure5")."""
    defaults = [p["default"] for p in catalog()[name]["params"]]
    return vstpreset.replace_component(blob, _rename(vstpreset.component(blob), name, defaults))


def _rename(comp: bytes, name: str, defaults: list[float]) -> bytes:
    # JUCE writes its state as "VC2!" + 32-bit size + XML text, then its own private data.
    if comp[:4] != b"VC2!":
        raise ValueError("unexpected state format")
    n = struct.unpack_from("<I", comp, 4)[0]
    xml, rest = comp[8:8 + n], comp[8 + n:]
    value = name.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").encode()
    xml, hits = re.subn(rb'currentProcessorName="[^"]*"', b'currentProcessorName="' + value + b'"', xml)
    if hits != 1:
        raise ValueError("algorithm name not found in state")
    # The plugin reads every slot back on load, so each starts at the new algorithm's default.
    def value_for(m):
        i = int(m.group(1))
        return b' awp_%d="%.6g"' % (i, defaults[i] if i < len(defaults) else 0.0)
    xml = re.sub(rb' awp_(\d+)="[^"]*"', value_for, xml)
    return b"VC2!" + struct.pack("<I", len(xml)) + xml + rest
