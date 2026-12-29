"""Ações locais do NexusDeck. Nenhum texto recebido é executado."""
import asyncio
import ctypes as c
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from collections import deque
from audio_devices import endpoint, invoke, toggle_microphone, switch_output, device_status

ROOT = Path(__file__).resolve().parents[1]
OK, NO_SESSION, UNAVAILABLE, ERROR = range(4)
APPS = {6: "System32/calc.exe", 7: "System32/notepad.exe", 8: "explorer.exe"}
MEDIA = {3: "try_skip_previous_async", 4: "try_toggle_play_pause_async", 5: "try_skip_next_async"}


def read_audio(ptr):
    level, mute = c.c_float(), c.c_int()
    invoke(ptr, 9, (c.c_void_p,), c.byref(level))
    invoke(ptr, 15, (c.c_void_p,), c.byref(mute))
    return level.value, bool(mute.value)


def set_level(ptr, level):
    invoke(ptr, 7, (c.c_float, c.c_void_p), max(0, min(1, level)), None)


def volume(action):
    with endpoint() as ptr:
        level, mute = read_audio(ptr)
        if action in (0, 2):
            set_level(ptr, level + (-.05 if action == 0 else .05))
        elif action == 1:
            invoke(ptr, 14, (c.c_int, c.c_void_p), int(not mute), None)
        level, mute = read_audio(ptr)
        return round(level * 100), mute


async def transport(action, manager):
    current = (await manager.request_async()).get_current_session()
    if current is None:
        return NO_SESSION
    return OK if await getattr(current, MEDIA[action])() else UNAVAILABLE


def media(action):
    deps = str(ROOT / "emulator/cache/winrt_deps")
    if deps not in sys.path:
        sys.path.insert(0, deps)
    try:
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager
    except ImportError:
        return UNAVAILABLE

    async def dispatch():
        return await asyncio.wait_for(transport(action, GlobalSystemMediaTransportControlsSessionManager), 4)
    return asyncio.run(dispatch())


def launch(action):
    exe = Path(os.environ["SystemRoot"]) / APPS[action]
    return subprocess.Popen([str(exe)], cwd=exe.parent, shell=False)


def windows_action(action):
    status = OK
    if action in ("M", "O"):
        try:
            ok = toggle_microphone() if action == "M" else switch_output()
            if not ok:
                status = UNAVAILABLE
        except OSError as exc:
            if getattr(exc, 'winerror', None) == 1168 or "80070490" in str(exc):
                status = UNAVAILABLE
            else:
                raise
    elif action in MEDIA:
        status = media(action)
    elif action in APPS:
        launch(action)
    elif action not in (0, 1, 2, 9):
        raise ValueError(action)
    try:
        level, muted = volume(action)
    except OSError:
        if action in (0, 1, 2, 9):
            status = UNAVAILABLE
        level, muted = 999, False
    return status, level, muted


class Controls:
    """Cada pedido da VM precisa corresponder a uma liberação local recente."""
    def __init__(self, execute=windows_action, clock=time.monotonic, devices=None):
        self.execute = execute
        self.clock = clock
        self.taps = deque(maxlen=16)
        self.expected = 0
        self.last_press = {}
        self.received = 0
        self.displayed = 0
        self.last_audio = None
        self.next_poll = 0
        self.devices = devices
        self.last_devices = None

    def device_update(self):
        if self.devices is None:
            return []
        state = self.devices()
        if state == self.last_devices:
            return []
        self.last_devices = state
        mic, output = state
        return [f"N2D {mic} {output}\n".encode("ascii")]

    def authorize(self, tile):
        mic = self.last_devices[0] if self.last_devices else 2
        self.taps.append((tile, self.clock(), mic))

    def poll_audio(self):
        """Uma consulta de leitura em repouso. Só envia valores alterados."""
        now = self.clock()
        if self.expected == 0 or now < self.next_poll:
            return []
        self.next_poll = now + .8
        try:
            _, level, mute = self.execute(9)
        except OSError:
            level, mute = 999, False
        replies = []
        if self.last_audio != (level, mute):
            self.last_audio = level, mute
            replies.append(f"N2V {level:03d} {int(mute)}\n".encode("ascii"))
        return replies + self.device_update()

    def process(self, line):
        if line == "N2Q":
            return self.poll_audio()
        if line == "N2K" or re.fullmatch(r"N2(?:S|A [0-9]{4} [0-9MO] [0-3]) [0-9]{3} [01]", line):
            # O ARM já desenhou a alteração no framebuffer.
            self.displayed += 1
            return []
        match = re.fullmatch(r"N2T ([0-9]{4}) ([0-9MO])", line)
        if not match:
            return []
        seq = int(match[1])
        action = int(match[2]) if match[2].isdigit() else match[2]
        if seq != self.expected or (seq == 0) != (action == 9):
            return []
        self.expected = seq % 9999 + 1
        now = self.clock()
        status = UNAVAILABLE
        # Recusar um clique ou falhar na mídia não invalida o último volume.
        level, mute = self.last_audio or (999, False)
        allowed = action == 9
        while self.taps and now - self.taps[0][1] >= 2:
            self.taps.popleft()
        if not allowed and self.taps:
            tile, _, mic = self.taps.popleft()
            allowed = tile == action
            if allowed and action == "M":
                # Uma mudança externa durante o toque não deve inverter a intenção.
                allowed = mic != 2 and self.devices is not None and self.devices()[0] == mic
        limit = 1 if action in APPS else .5 if action in ("M", "O") else 0
        if limit and now - self.last_press.get(action, -10) < limit:
            allowed = False
        if allowed:
            if limit:
                self.last_press[action] = now
            try:
                status, level, mute = self.execute(action)
            except Exception as exc:
                print("Controle", action, type(exc).__name__, str(exc), flush=True)
                status = ERROR
        self.last_audio = level, mute
        self.received += 1
        replies = [f"N2R {seq:04d} {action} {status} {level:03d} {int(mute)}\n".encode("ascii")]
        if action in (9, "M", "O"):
            replies.extend(self.device_update())
        return replies
