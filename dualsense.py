"""Windows USB DualSense transport. Only the gamepad HID interface is opened.

Uses Pygame's SDL2 HIDAPI, without starting SDL's own game controller driver.
All HID operations belong to a single worker. Reports include the ID byte.
"""
import ctypes as ct
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import sys
import threading
from time import monotonic

import pygame


@lru_cache(None)
def sdl():
    for directory in (Path(pygame.__file__).parent, Path(sys.executable).parent,
                      Path(getattr(sys, "_MEIPASS", sys.executable)).resolve()):
        dll = directory / "SDL2.dll"
        if dll.is_file():
            return ct.CDLL(str(dll))
    raise OSError("SDL2.dll unavailable")


def bind(name, result, *args):
    fn = getattr(sdl(), "SDL_" + name)
    fn.restype, fn.argtypes = result, list(args)
    return fn


@dataclass(frozen=True, slots=True)
class Pad:
    l: float = 0
    r: float = 0
    x: float = 0
    y: float = 0
    buttons: frozenset = frozenset()


def decode(data):
    if len(data) != 64 or data[0] != 1:
        raise ValueError("Expected a USB input report")
    d = data[8] & 15
    buttons = {key for key, yes in (
        ("left", d in (5, 6, 7) or data[9] & 1),
        ("right", d in (1, 2, 3) or data[9] & 2),
        ("up", d in (7, 0, 1)), ("down", d in (3, 4, 5)),
        ("square", data[8] & 16), ("cross", data[8] & 32),
        ("circle", data[8] & 64), ("triangle", data[8] & 128),
        ("options", data[9] & 32), ("pad", data[10] & 2))
        if yes}
    return Pad(data[5]/255, data[6]/255, (data[1]-127.5)/127.5,
               (data[2]-127.5)/127.5, frozenset(buttons))


OFF = bytes([5]) + bytes(10)


@lru_cache(512)
def feedback(zones):
    """Ten absolute force values, each 0 (off) or 1..8. Zone 0 is nearest rest."""
    if len(zones) != 10 or any(not 0 <= f <= 8 for f in zones):
        raise ValueError("Invalid adaptive trigger curve")
    active = sum(1 << i for i, f in enumerate(zones) if f)
    if not active:
        return OFF
    values = sum((f-1) << (3*i) for i, f in enumerate(zones) if f)
    return b"\x21" + active.to_bytes(2, "little") + values.to_bytes(4, "little") + bytes(4)


def report(left=OFF, right=OFF, motors=None):
    """None selects audio haptics. A pair requests legacy motor emulation."""
    packet = bytearray(48)
    packet[0] = 2
    packet[1] = 0x0c if motors is None else 0x0f
    if motors is not None:
        packet[4], packet[3] = motors
    packet[11:22] = right
    packet[22:33] = left
    return bytes(packet)


NEUTRAL = report()


class DeviceInfo(ct.Structure):
    pass


P = ct.c_void_p
I = ct.c_int
S = ct.c_ushort
InfoPtr = ct.POINTER(DeviceInfo)
DeviceInfo._fields_ = [
    ("path", ct.c_char_p), ("vid", S), ("pid", S), ("serial", P),
    ("release", S), ("manufacturer", P), ("product", P),
    ("page", S), ("usage", S), ("interface", I), ("cls", I),
    ("sub", I), ("protocol", I), ("next", InfoPtr)]


class USB:
    def __init__(self):
        self.enumerate = bind("hid_enumerate", InfoPtr, S, S)
        self.free = bind("hid_free_enumeration", None, InfoPtr)
        self.open_path = bind("hid_open_path", P, ct.c_char_p, I)
        self.read_in = bind("hid_read_timeout", I, P, P, ct.c_size_t, I)
        self.write_out = bind("hid_write", I, P, P, ct.c_size_t)
        self.close_handle = bind("hid_close", None, P)
        self.handle = None
        self.buf = ct.create_string_buffer(128)

    def open(self):
        head = node = self.enumerate(0x054c, 0)
        try:
            while node:
                info = node.contents
                node = info.next
                if info.pid not in (0x0ce6, 0x0df2) or info.page != 1 or info.usage != 5:
                    continue
                # Bluetooth HID has a different path and protocol.
                if b"vid_054c&pid_" not in (info.path or b"").lower():
                    continue
                self.handle = self.open_path(info.path, 0)
                if self.handle:
                    data = self.read(350)
                    if data and len(data) == 64 and data[0] == 1:
                        return data
                    self.close_handle(self.handle)
                    self.handle = None
        finally:
            if head:
                self.free(head)
        return None

    def read(self, timeout=4):
        size = self.read_in(self.handle, self.buf, len(self.buf), timeout)
        if size < 0:
            raise OSError("USB read failed")
        return self.buf.raw[:size]

    def send(self, data):
        if self.write_out(self.handle, data, len(data)) < len(data):
            raise OSError("USB output failed")

    def close(self):
        if self.handle:
            try:
                self.send(NEUTRAL)
            except OSError:
                pass
            self.close_handle(self.handle)
            self.handle = None


class Controller:
    """Publish immutable snapshots so the render thread never blocks on USB."""
    def __init__(self):
        self.pad = None
        self.error = ""
        self.writes = 0
        self.reads = 0
        self.command = (0, NEUTRAL)
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.run, name="USB DualSense", daemon=True)
        self.thread.start()

    def output(self, packet=NEUTRAL):
        self.command = (monotonic(), packet)

    def run(self):
        try:
            device = USB()
        except (OSError, AttributeError) as exc:
            self.error = str(exc)
            return
        while not self.stop.is_set():
            try:
                data = device.open()
                if data:
                    self.error = ""
                    last = None
                    last_input = last_write = connected = monotonic()
                    while not self.stop.is_set():
                        now = monotonic()
                        if data:
                            self.pad = decode(data)
                            last_input = now
                            self.reads += 1
                        if now - last_input > .65:
                            raise OSError("USB timed out")
                        when, request = self.command
                        if when < connected or now - when > .25:
                            request = NEUTRAL
                        if request != last or (request != NEUTRAL and now - last_write > .4):
                            device.send(request)
                            self.writes += 1
                            last, last_write = request, now
                        data = device.read()
            except (OSError, ValueError) as exc:
                self.error = str(exc)
            finally:
                self.pad = None
                device.close()
            self.stop.wait(1.2)

    def close(self):
        self.output()
        self.stop.set()
        self.thread.join(1.5)
