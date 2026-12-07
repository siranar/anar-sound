"""Loads a .nam model (and optionally a cabinet IR) into Neural Amp Modeler.

The plugin keeps both file paths in its saved state and loads them when the state
is restored, so the state blob is rewritten with the new paths.
State (iPlug2): header string, version string, model path, IR path, then parameters.
Each string is a 32-bit length followed by UTF-8 bytes.
"""
import os
import struct

from . import vstpreset

HEADER = b"###NeuralAmpModeler###"


def _read_str(data: bytes, pos: int) -> tuple[bytes, int]:
    n = struct.unpack_from("<i", data, pos)[0]
    return data[pos + 4:pos + 4 + n], pos + 4 + n


def _put_str(text: bytes) -> bytes:
    return struct.pack("<i", len(text)) + text


def paths(blob: bytes) -> tuple[str, str]:
    comp = vstpreset.component(blob)
    header, pos = _read_str(comp, 0)
    if header != HEADER:
        raise ValueError("not a Neural Amp Modeler state (or a version before 0.7.9)")
    _, pos = _read_str(comp, pos)
    model, pos = _read_str(comp, pos)
    ir, pos = _read_str(comp, pos)
    return model.decode("utf-8"), ir.decode("utf-8")


def set_files(blob: bytes, model: str | None = None, ir: str | None = None) -> bytes:
    """Returns the state with new file paths. None keeps the current one, "" clears it."""
    comp = vstpreset.component(blob)
    header, pos = _read_str(comp, 0)
    if header != HEADER:
        raise ValueError("not a Neural Amp Modeler state (or a version before 0.7.9)")
    version, pos = _read_str(comp, pos)
    old_model, pos = _read_str(comp, pos)
    old_ir, pos = _read_str(comp, pos)
    params = comp[pos:]

    def pick(new, old):
        if new is None:
            return old
        return os.path.abspath(new).encode("utf-8") if new else b""

    data = (_put_str(header) + _put_str(version) + _put_str(pick(model, old_model))
            + _put_str(pick(ir, old_ir)) + params)
    return vstpreset.replace_component(blob, data)
