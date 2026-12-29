"""Controle de dispositivos Core Audio na thread da ponte serial. Não captura áudio."""
import ctypes as c
from contextlib import contextmanager
import re
import time
import unicodedata
import uuid

P, I = c.c_void_p, c.c_int
RENDER, CAPTURE = 0, 1
CONSOLE, MULTIMEDIA, COMMUNICATIONS = 0, 1, 2


def guid(text):
    return (c.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)


def checked(hr):
    if hr < 0:
        raise OSError(f"HRESULT 0x{hr & 0xffffffff:08x}")


def invoke(ptr, index, types, *args):
    address = c.cast(ptr, c.POINTER(c.POINTER(c.c_void_p))).contents[index]
    method = c.WINFUNCTYPE(c.c_long, c.c_void_p, *types)(address)
    checked(method(ptr, *args))


@contextmanager
def interface():
    ptr = P()
    try:
        yield ptr
    finally:
        if ptr:
            invoke(ptr, 2, ())  # IUnknown::Release


@contextmanager
def create(cls, iid):
    with interface() as ptr:
        checked(c.windll.ole32.CoCreateInstance(c.byref(guid(cls)), None, 23,
                                               c.byref(guid(iid)), c.byref(ptr)))
        yield ptr


@contextmanager
def enumerator():
    ole = c.windll.ole32
    hr = ole.CoInitializeEx(None, 0)
    if hr != -2147417850:  # RPC_E_CHANGED_MODE indica COM já inicializado em STA
        checked(hr)
    try:
        with create("BCDE0395-E52F-467C-8E3D-C4579291692E",
                    "A95664D2-9614-4F35-A746-DE8DB63617E6") as enum:
            yield enum
    finally:
        if hr >= 0:
            ole.CoUninitialize()


@contextmanager
def endpoint(flow=RENDER):
    with enumerator() as enum, interface() as device, interface() as audio:
        invoke(enum, 4, (I, I, P), flow, MULTIMEDIA, c.byref(device))
        iid = guid("5CDF2C82-841E-4546-9722-0CF74078229A")
        invoke(device, 3, (P, I, P, P), c.byref(iid), 23, None, c.byref(audio))
        yield audio


def muted(ptr):
    value = I()
    invoke(ptr, 15, (P,), c.byref(value))
    return bool(value.value)


def toggle_microphone():
    with endpoint(CAPTURE) as mic:
        target = not muted(mic)
        invoke(mic, 14, (I, P), int(target), None)
        return muted(mic) == target


def device_id(device):
    value = P()
    invoke(device, 5, (P,), c.byref(value))
    try:
        return c.wstring_at(value)
    finally:
        c.windll.ole32.CoTaskMemFree(value)


def default_id(enum, role):
    with interface() as device:
        invoke(enum, 4, (I, I, P), RENDER, role, c.byref(device))
        return device_id(device)


class PropertyKey(c.Structure):
    _fields_ = [("fmtid", c.c_ubyte * 16), ("pid", c.c_uint32)]


class PropertyValue(c.Structure):
    _fields_ = [("kind", c.c_uint16), ("reserved", c.c_uint16 * 3),
                ("value", P), ("extra", P)]


def friendly_name(device):
    key = PropertyKey(guid("A45C254E-DF1C-4EFD-8020-67D146A850E0"), 14)
    with interface() as store:
        invoke(device, 4, (I, P), 0, c.byref(store))
        prop = PropertyValue()
        invoke(store, 5, (P, P), c.byref(key), c.byref(prop))
        try:
            return c.wstring_at(prop.value) if prop.kind == 31 and prop.value else "AUDIO"
        finally:
            c.windll.ole32.PropVariantClear(c.byref(prop))


def outputs(enum):
    items = []
    with interface() as collection:
        invoke(enum, 3, (I, I, P), RENDER, 1, c.byref(collection))  # DEVICE_STATE_ACTIVE
        count = c.c_uint()
        invoke(collection, 3, (P,), c.byref(count))
        for index in range(count.value):
            with interface() as device:
                invoke(collection, 4, (c.c_uint, P), index, c.byref(device))
                items.append((device_id(device), friendly_name(device)))
    return sorted(items, key=lambda item: (item[1].casefold(), item[0]))


def output_label(items, selected):
    for number, (key, name) in enumerate(items, 1):
        if key == selected:
            plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
            clean = re.sub(r"[^A-Z0-9()./+_-]+", " ", plain.upper()).strip()
            clean = clean.replace("HIGH DEFINITION AUDIO DEVICE", "HD AUDIO").replace("HIGH DEFINITION AUDIO", "HD AUDIO")
            prefix = f"{number}/{len(items)} "
            name = clean or "AUDIO"
            if len(prefix + name) > 45:
                name = name[:42-len(prefix)] + "..."
            return prefix + name
    return "SEM SAIDA"


def device_status():
    try:
        with endpoint(CAPTURE) as mic:
            state = int(muted(mic))
    except OSError:
        state = 2
    try:
        with enumerator() as enum:
            name = output_label(outputs(enum), default_id(enum, MULTIMEDIA))
    except OSError:
        name = "SEM SAIDA"
    return state, name


def next_output(items, current):
    keys = [key for key, _ in items]
    if len(keys) < 2 or current not in keys:
        return None
    return keys[(keys.index(current) + 1) % len(keys)]


def set_default(policy, role, device):
    # IPolicyConfig::SetDefaultEndpoint. Somente IDs enumerados no PC.
    invoke(policy, 13, (c.c_wchar_p, I), device, role)


def change_roles(enum, policy, targets):
    previous = {role: default_id(enum, role) for role in targets}
    changed = []
    try:
        for role, device in targets.items():
            if previous[role] != device:
                set_default(policy, role, device)
                changed.append(role)
        for _ in range(10):
            if all(default_id(enum, r) == d for r, d in targets.items()):
                return True
            time.sleep(.05)
        raise OSError("O Windows não confirmou a saída")
    except OSError:
        for role in reversed(changed):
            try:
                if default_id(enum, role) == targets[role]:
                    set_default(policy, role, previous[role])
            except OSError:
                pass
        raise


def policy_client():
    return create("870AF99C-171D-4F9E-AF0D-E63DF40C2BC9",
                  "F8679F50-850A-41CF-9C72-430F290290C8")


def switch_output():
    with enumerator() as enum:
        target = next_output(outputs(enum), default_id(enum, MULTIMEDIA))
        if target is None:
            return False
        with policy_client() as policy:
            return change_roles(enum, policy, {CONSOLE: target, MULTIMEDIA: target})
