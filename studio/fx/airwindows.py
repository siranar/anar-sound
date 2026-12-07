"""Picks the algorithm in Airwindows Consolidated.

The plugin keeps its algorithm in its saved state, not in a parameter, so the
state blob pedalboard returns (a .vstpreset) is rewritten with the new name.
"""
import functools
import json
import os
import re
import struct

CATALOG = os.path.join(os.path.dirname(__file__), "airwindows.json")
HEADER = 48  # "VST3", version, class id (32 chars), offset of the chunk list


def _chunks(blob: bytes) -> tuple[int, list[tuple[bytes, int, int]]]:
    if blob[:4] != b"VST3":
        raise ValueError("not a VST3 preset")
    list_at = struct.unpack_from("<q", blob, 40)[0]
    if blob[list_at:list_at + 4] != b"List":
        raise ValueError("chunk list missing")
    count = struct.unpack_from("<i", blob, list_at + 4)[0]
    entries = []
    for i in range(count):
        at = list_at + 8 + i * 20
        cid = blob[at:at + 4]
        offset, size = struct.unpack_from("<qq", blob, at + 4)
        entries.append((cid, offset, size))
    return list_at, entries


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
    _, entries = _chunks(blob)
    out = bytearray(blob[:HEADER])
    placed = []
    for cid, offset, size in entries:
        data = blob[offset:offset + size]
        if cid == b"Comp":
            data = _rename(data, name, [p["default"] for p in catalog()[name]["params"]])
        placed.append((cid, len(out), len(data)))
        out += data
    list_at = len(out)
    out += b"List" + struct.pack("<i", len(placed))
    for cid, offset, size in placed:
        out += cid + struct.pack("<qq", offset, size)
    struct.pack_into("<q", out, 40, list_at)
    return bytes(out)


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
