"""Synthetic mechanics for speakers and the DualSense's two grip actuators."""
from array import array
import ctypes as ct
import math
import random
from time import monotonic

import pygame
from dualsense import bind, P, I, S

RATE = 48000
TAU = math.tau

# (delay, duration, fundamental, amplitude, brightness / impact noise)
SOUNDS = {
    "touch": [(0, .034, 1610, .105, .42)],
    "tension": [(0, .041, 376, .095, .32)],
    "tight": [(0, .071, 226, .125, .85)],
    "return": [(0, .044, 1114, .065, .39)],
    "spring": [(0, .084, 588, .075, .27)],
    "stop": [(0, .052, 280, .14, .55)],
    "hollow": [(0, .052, 760, .082, .36)],
    "move": [(0, .038, 824, .065, 1.4), (.024, .033, 1401, .102, .48)],
    "click": [(0, .026, 2270, .15, .58), (.004, .045, 674, .16, .26)],
    "drop": [(0, .045, 712, .152, .46), (.026, .038, 541, .129, .42)],
    "jam": [(0, .068, 191, .24, .92), (.035, .081, 318, .16, .57)],
    "open": [(0, .19, 154, .16, .96), (.068, .07, 373, .11, .5),
             (.134, .112, 248, .28, .73), (.142, .205, 92, .34, .25),
             (.164, .32, 622, .16, .4), (.173, .24, 1311, .089, .19)],
}

# delay, duration, start/end frequency, left and right amplitudes
GRIPS = {
    "tension": [(0, .023, 140, 92, .26, 0)],
    "tight": [(0, .049, 82, 56, .29, .03)],
    "return": [(0, .015, 118, 156, .01, .125)],
    "spring": [(0, .029, 98, 145, .035, .19)],
    "move": [(0, .016, 163, 118, .09, .19)],
    "stop": [(0, .027, 99, 60, .16, .26)],
    "hollow": [(0, .013, 215, 186, .05, .09)],
    "click": [(0, .035, 165, 123, 0., .43)],
    "drop": [(0, .027, 162, 87, .29, .29), (.029, .015, 144, 112, .08, .17)],
    "jam": [(0, .04, 86, 61, .13, .51), (.059, .043, 81, 60, .19, .45)],
    "open": [(0, .127, 128, 50, .39, .2), (.128, .076, 114, 42, .7, .49),
             (.19, .091, 74, 39, .32, .29)]
}


def synth(layers, seed):
    rnd = random.Random(seed)
    data = [0.] * (2 + int(RATE*max(t+d for t, d, *_ in layers)))
    for t, duration, freq, volume, noise in layers:
        offset, count = int(t*RATE), int(duration*RATE)
        for i in range(count):
            phase = TAU*freq*i/RATE
            u = i/count
            ringing = math.sin(phase) + .4*math.sin(phase*2.72) + .19*math.sin(phase*4.17)
            impact = rnd.uniform(-1., 1.) * noise * math.exp(-12*u)
            data[offset+i] += volume * (ringing*.7*math.exp(-5.7*u) + impact)
    out = array("h")
    for val in data:
        sample = int(32767 * max(-.93, min(.93, val)))
        out.extend((sample, sample))
    return out.tobytes()


def waveform(layers, scale):
    frames = 2 + int(RATE*max(t+d for t, d, *_ in layers))
    data = array("h", [0]) * (4*frames)
    for t, d, f0, f1, l, r in layers:
        offset = int(t*RATE)
        for i in range(int(d*RATE)):
            u = i/(RATE*d)
            phase = TAU*(f0+.5*(f1-f0)*u)*i/RATE
            a = scale*32767*math.sin(phase)*(1-u)**1.4*min(1, i/24)
            # Front stereo pair always stays silent on this endpoint.
            data[(offset+i)*4+2] += int(l*a)
            data[(offset+i)*4+3] += int(r*a)
    return data.tobytes()


class Spec(ct.Structure):
    _fields_ = [("freq", I), ("format", S), ("channels", ct.c_ubyte),
                ("silence", ct.c_ubyte), ("samples", S), ("pad", S),
                ("size", ct.c_uint), ("callback", P), ("userdata", P)]


class Audio:
    def __init__(self):
        self.fx = {}
        self.dev = 0
        self.sound = True
        self.mode = 0  # auto, rumble, off
        self.retry = 0
        self.until, self.pair = 0, (0, 0)
        self.samples = {}
        self.api = False
        try:
            pygame.mixer.init(RATE, -16, 2, 256, allowedchanges=0)
            pygame.mixer.set_num_channels(24)
            self.fx = {name: pygame.mixer.Sound(buffer=synth(layers, name))
                       for name, layers in SOUNDS.items()}
        except pygame.error:
            pass
        try:
            self.num = bind("GetNumAudioDevices", I, I)
            self.name = bind("GetAudioDeviceName", ct.c_char_p, I, I)
            self.spec = bind("GetAudioDeviceSpec", I, I, I, P)
            self.open = bind("OpenAudioDevice", ct.c_uint, ct.c_char_p, I, P, P, I)
            self.close_dev = bind("CloseAudioDevice", None, ct.c_uint)
            self.pause = bind("PauseAudioDevice", None, ct.c_uint, I)
            self.queue = bind("QueueAudio", I, ct.c_uint, P, ct.c_uint)
            self.clear = bind("ClearQueuedAudio", None, ct.c_uint)
            self.status = bind("GetAudioDeviceStatus", I, ct.c_uint)
            self.api = True
        except (AttributeError, OSError):
            pass

    def connect(self, connected):
        if not self.api:
            return
        if not connected or self.mode or (self.dev and self.status(self.dev) != 1):
            self.close()
        if self.dev or not connected or self.mode or monotonic() < self.retry:
            return
        self.retry = monotonic()+4
        for i in range(self.num(0)):
            name = self.name(i, 0)
            if not name or not any(s in name.lower() for s in (b"dualsense", b"wireless controller")):
                continue
            info = Spec()
            if self.spec(i, 0, ct.byref(info)) or info.channels != 4:
                continue
            want, got = Spec(RATE, 0x8010, 4, 0, 256), Spec()
            self.dev = self.open(name, 0, ct.byref(want), ct.byref(got), 0)
            if self.dev:
                self.pause(self.dev, 0)
                break

    def play(self, event, pos=.5, intensity=2):
        if self.sound and event in self.fx:
            channel = self.fx[event].play()
            if channel:
                p = pos if event != "open" else .5
                channel.set_volume(.93 - .47*p, .46 + .47*p)
        if self.mode == 2 or event not in GRIPS:
            return
        key = event, intensity
        influence = (.74, .74, .94, 1.07)[intensity]
        layers = GRIPS[event]
        if self.dev:
            if key not in self.samples:
                self.samples[key] = waveform(layers, influence)
            buf = self.samples[key]
            self.clear(self.dev)
            if self.queue(self.dev, buf, len(buf)) < 0:
                self.close()
            else:
                return
        self.until = monotonic() + min(.2, max(.025, max(t+d for t, d, *_ in layers)))
        self.pair = tuple(min(255, int(influence*305*max(v[i] for v in layers))) for i in (4, 5))

    def motors(self):
        if self.dev or self.mode == 2:
            return None
        return self.pair if monotonic() < self.until else (0, 0)

    def stop(self):
        self.until = 0
        if self.dev:
            self.clear(self.dev)

    def close(self):
        self.stop()
        if self.dev:
            self.close_dev(self.dev)
            self.dev = 0
