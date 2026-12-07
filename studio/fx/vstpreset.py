"""Rewrites the component part of a VST3 preset blob (pedalboard's preset_data).

Layout: "VST3", version, class id (32 chars), offset of the chunk list, the chunks,
then the list ("List", count, then per chunk: id, offset, size).
"""
import struct

HEADER = 48


def chunks(blob: bytes) -> list[tuple[bytes, bytes]]:
    if blob[:4] != b"VST3":
        raise ValueError("not a VST3 preset")
    list_at = struct.unpack_from("<q", blob, 40)[0]
    if blob[list_at:list_at + 4] != b"List":
        raise ValueError("chunk list missing")
    count = struct.unpack_from("<i", blob, list_at + 4)[0]
    out = []
    for i in range(count):
        at = list_at + 8 + i * 20
        offset, size = struct.unpack_from("<qq", blob, at + 4)
        out.append((blob[at:at + 4], blob[offset:offset + size]))
    return out


def component(blob: bytes) -> bytes:
    return dict(chunks(blob))[b"Comp"]


def replace_component(blob: bytes, data: bytes) -> bytes:
    out = bytearray(blob[:HEADER])
    placed = []
    for cid, old in chunks(blob):
        new = data if cid == b"Comp" else old
        placed.append((cid, len(out), len(new)))
        out += new
    list_at = len(out)
    out += b"List" + struct.pack("<i", len(placed))
    for cid, offset, size in placed:
        out += cid + struct.pack("<qq", offset, size)
    struct.pack_into("<q", out, 40, list_at)
    return bytes(out)
