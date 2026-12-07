"""Walks the steps a host takes to open a VST3 bundle and prints where it stops.

usage: python tools/vst3_diag.py <plugin.vst3 file or bundle folder> [plugin count to try, default 2]

Windows only. Each step is printed before it runs, so if the plugin crashes
Python the last line shows which step it was.
"""
import ctypes
import os
import struct
import sys

from ctypes import POINTER, WINFUNCTYPE, byref, c_char, c_int32, c_void_p


def step(text):
    print(text, flush=True)


def uid(l1, l2, l3, l4):
    """VST3 interface id in the byte order the Windows SDK uses (COM layout)."""
    return struct.pack("<IHH", l1, l2 >> 16, l2 & 0xFFFF) + l3.to_bytes(4, "big") + l4.to_bytes(4, "big")


ICOMPONENT = uid(0xE831FF31, 0xF2D54301, 0x928EBBEE, 0x25697802)
IEDITCONTROLLER = uid(0xDCD7BBE3, 0x7742448D, 0xA874AACC, 0x979C759E)
IAUDIOPROCESSOR = uid(0x42043F99, 0xB7DA453C, 0xA569E79D, 0x9AAEC33D)


class PFactoryInfo(ctypes.Structure):
    _fields_ = [("vendor", c_char * 64), ("url", c_char * 256), ("email", c_char * 128), ("flags", c_int32)]


class PClassInfo(ctypes.Structure):
    _fields_ = [("cid", c_char * 16), ("cardinality", c_int32), ("category", c_char * 32), ("name", c_char * 64)]


IHOSTAPPLICATION = uid(0x58E595CC, 0xDB2D4969, 0x8B6AAF8C, 0x36A664E5)
FUNKNOWN = uid(0x00000000, 0x00000000, 0xC0000000, 0x00000046)


class _Host:
    """A minimal IHostApplication, like the one a host passes to initialize()."""

    def __init__(self, no_interface):
        qi = WINFUNCTYPE(c_int32, c_void_p, c_void_p, POINTER(c_void_p))
        ref = WINFUNCTYPE(ctypes.c_uint32, c_void_p)
        get_name = WINFUNCTYPE(c_int32, c_void_p, c_void_p)
        create = WINFUNCTYPE(c_int32, c_void_p, c_void_p, c_void_p, POINTER(c_void_p))

        def query(this, iid, out):
            if ctypes.string_at(iid, 16) in (IHOSTAPPLICATION, FUNKNOWN):
                out[0] = this
                return 0
            out[0] = None
            return no_interface

        def name(this, buf):
            text = "ANAR test".encode("utf-16-le") + b"\0\0"
            ctypes.memmove(buf, text, len(text))
            return 0

        def make(this, cid, iid, out):
            out[0] = None
            return no_interface

        self._fns = [qi(query), ref(lambda this: 1), ref(lambda this: 1), get_name(name), create(make)]
        self._vtable = (c_void_p * 5)(*[ctypes.cast(f, c_void_p) for f in self._fns])
        self._obj = c_void_p(ctypes.addressof(self._vtable))
        self.ptr = ctypes.addressof(self._obj)


def method(obj, index, *argtypes):
    vtable = ctypes.cast(ctypes.cast(obj, POINTER(c_void_p))[0], POINTER(c_void_p))
    return WINFUNCTYPE(c_int32, c_void_p, *argtypes)(vtable[index])


def main():
    bundle = os.path.abspath(sys.argv[1])
    tries = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    name = os.path.basename(bundle)
    dll_path = bundle if os.path.isfile(bundle) else os.path.join(bundle, "Contents", "x86_64-win", name)
    step(f"dosya: {dll_path} ({'var' if os.path.isfile(dll_path) else 'YOK'})")

    step("1. LoadLibrary")
    dll = ctypes.WinDLL(dll_path)

    step("2. InitDll")
    init = dll.InitDll
    init.restype = ctypes.c_bool
    step(f"   sonuç: {init()}")

    step("3. GetPluginFactory")
    get = dll.GetPluginFactory
    get.restype = c_void_p
    factory = get()
    step(f"   sonuç: {'NULL' if not factory else hex(factory)}")
    if not factory:
        return

    info = PFactoryInfo()
    r = method(factory, 3, POINTER(PFactoryInfo))(factory, byref(info))
    step(f"4. getFactoryInfo: {r}, satıcı={info.vendor.decode(errors='replace')!r}")

    count = method(factory, 4)(factory)
    step(f"5. countClasses: {count}")

    context = _Host(-2147467262 if os.name == "nt" else -1)  # kNoInterface
    tried = 0
    for i in range(count):
        ci = PClassInfo()
        r = method(factory, 5, c_int32, POINTER(PClassInfo))(factory, i, byref(ci))
        category = ci.category.decode(errors="replace")
        if category != "Audio Module Class":
            continue
        label = ci.name.decode(errors="replace")
        step(f"6. sınıf {i}: {label!r} (getClassInfo {r})")
        cid = ci.cid  # raw 16 bytes
        obj = c_void_p()
        create = method(factory, 6, ctypes.c_char_p, ctypes.c_char_p, POINTER(c_void_p))
        r = create(factory, cid, ICOMPONENT, byref(obj))
        step(f"   createInstance(IComponent): {r}, nesne={'NULL' if not obj.value else 'var'}")
        if obj.value:
            r = method(obj.value, 3, c_void_p)(obj.value, context.ptr)
            step(f"   IComponent.initialize: {r}")
            ins = method(obj.value, 7, c_int32, c_int32)(obj.value, 0, 0)
            outs = method(obj.value, 7, c_int32, c_int32)(obj.value, 0, 1)
            step(f"   ses girişi/çıkışı veri yolu: {ins}/{outs}")
            proc = c_void_p()
            r = method(obj.value, 0, ctypes.c_char_p, POINTER(c_void_p))(obj.value, IAUDIOPROCESSOR, byref(proc))
            step(f"   IAudioProcessor: {r}")
            cls = (c_char * 16)()
            r = method(obj.value, 5, POINTER(c_char * 16))(obj.value, byref(cls))
            step(f"   getControllerClassId: {r}")
            if r == 0:
                ctl = c_void_p()
                r = create(factory, bytes(cls), IEDITCONTROLLER, byref(ctl))
                step(f"   createInstance(IEditController): {r}")
                if ctl.value:
                    r = method(ctl.value, 3, c_void_p)(ctl.value, context.ptr)
                    step(f"   IEditController.initialize: {r}")
        tried += 1
        if tried >= tries:
            break
    step("bitti")


if __name__ == "__main__":
    main()
