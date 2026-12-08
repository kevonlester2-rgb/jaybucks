"""Prada DS4Windows engine.

Reads any controller (SDL: Xbox, PlayStation, Switch, GameSir, 8BitDo, generic...),
applies your profile (dead zones, curves, remaps, turbo...) and sends the result to a
virtual Xbox 360 or DualShock 4 controller through ViGEmBus (vgamepad).
"""
import math
import os
import re
import sys
import threading
import time
import traceback

import winput

SRC = ['A', 'B', 'X', 'Y', 'LB', 'RB', 'LT', 'RT', 'View', 'Menu', 'LS click', 'RS click',
       'D-pad Up', 'D-pad Down', 'D-pad Left', 'D-pad Right', 'Guide', 'Share', 'Touchpad',
       'P1', 'P2', 'P3', 'P4']
OUT_NAMES = SRC[:17]                       # things a virtual pad has
TARGETS = ['Default', 'Unbound'] + OUT_NAMES
CURVES = ['Linear', 'Enhanced Precision', 'Quadratic', 'Cubic', 'Easeout Quad', 'Easeout Cubic', 'Custom']

STICK_DEF = dict(dzt='Radial', dz=0.0, mz=100.0, adz=0.0, mo=100.0, vs=100.0, sens=1.0, curve='Linear',
                 exp=1.0, sq=0, om='Controls', rot=0.0, fuzz=0.0, asb=0, asbd=135.0, asbt=5.0, xo=0.0, yo=0.0, inv=0)
TRIG_DEF = dict(dz=0.0, mz=100.0, adz=0.0, mo=100.0, sens=1.0, curve='Linear', exp=1.0, tsm='Disabled')


def new_profile():
    return {'ls': dict(STICK_DEF), 'rs': dict(STICK_DEF), 'l2': dict(TRIG_DEF), 'r2': dict(TRIG_DEF),
            'lb': {'mode': 'Static color', 'r': 0, 'g': 200, 'b': 60, 'bright': 100.0, 'speed': 50.0},
            'ot': {'rumble': 100.0, 'mouse': 1500.0, 'min_hold': 20.0}, 'map': {}, 'smap': {}, 'actions': []}


def fix_profile(p):
    """Fill in anything missing (older / hand-edited profiles)."""
    d = new_profile()
    for k, v in d.items():
        if k not in p:
            p[k] = v
        elif isinstance(v, dict):
            for kk, vv in v.items():
                p[k].setdefault(kk, vv)
    return p


def res(path):
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, path)


def kind_of(name, vid=None):
    n = (name or '').lower()
    if vid == 0x3537 or 'gamesir' in n or 'g7' in n:
        return 'g7se'
    if 'elite' in n:
        return 'elite' if '2' in n else 'elite1'
    if '360' in n:
        return 'x360'
    if 'series' in n:
        return 'series'
    if 'xbox' in n or 'xinput' in n:
        return 'one'
    if 'edge' in n and ('dualsense' in n or 'ps5' in n):
        return 'edge'
    if 'dualsense' in n or 'ps5' in n:
        return 'ds5'
    if 'dualshock' in n or 'ps4' in n or 'wireless controller' in n or 'playstation' in n or 'sony' in n:
        return 'ds4'
    if 'pro controller' in n or 'nintendo' in n or 'switch' in n:
        return 'switch'
    return 'one'


def src_of(kind, i):
    """Photo hotspot index -> source button name (None if it is not a real input)."""
    if i <= 16:
        return SRC[i]
    ps = kind in ('ds4', 'ds5', 'edge')
    if i == 17:
        if ps:
            return 'Touchpad'
        return 'P1' if kind in ('elite', 'elite1', 'g7se') else 'Share'
    if kind == 'edge' and 18 <= i <= 21:
        return 'P%d' % (i - 17)
    if kind in ('elite', 'elite1') and 18 <= i <= 20:
        return 'P%d' % (i - 16)
    if kind == 'g7se' and i == 18:
        return 'P2'
    if i == 25:
        return 'Share'
    return None


# ---------------------------------------------------------------- stick / trigger math
def curve(m, c):
    n = c['curve']
    if n == 'Enhanced Precision':
        return m * .5 if m < .4 else (m - .2 if m < .75 else 1.8 * m - .8)
    if n == 'Quadratic':
        return m * m
    if n == 'Cubic':
        return m ** 3
    if n == 'Easeout Quad':
        return 1 - (1 - m) ** 2
    if n == 'Easeout Cubic':
        return 1 - (1 - m) ** 3
    if n == 'Custom':
        return m ** max(.05, c['exp'])
    return m


def shape(m, c):
    """Dead zone -> max zone -> curve -> anti dead zone -> sensitivity -> max output (all 0..1)."""
    d = c['dz'] / 100.0
    z = max(c['mz'] / 100.0, d + .001)
    a = c['adz'] / 100.0
    if m <= d:
        return 0.0
    m = min(1.0, (m - d) / (z - d))
    m = curve(m, c)
    m = a + m * (1 - a)
    return max(0.0, min(1.0, m * c['sens'])) * c['mo'] / 100.0


class Stick:
    def __init__(self):
        self.px = self.py = 0.0
        self.hold = 0.0
        self.lx = self.ly = 0.0

    def process(self, x, y, c, now):
        """x right+, y DOWN+ (SDL style). Returns the same convention."""
        if c['asb']:
            if math.hypot(x - self.px, y - self.py) * 127 > c['asbd'] and math.hypot(x, y) < math.hypot(self.px, self.py):
                self.hold = now + c['asbt'] / 1000.0
            self.px, self.py = x, y
            if now < self.hold:
                return 0.0, 0.0
        x += c['xo'] / 100.0
        y += c['yo'] / 100.0
        if c['inv']:
            y = -y
        if c['rot']:
            r = math.radians(c['rot'])
            x, y = x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r)
        y = max(-1.0, min(1.0, y * c['vs'] / 100.0))
        x = max(-1.0, min(1.0, x))
        if c['dzt'] == 'Axial':
            ox = math.copysign(shape(abs(x), c), x)
            oy = math.copysign(shape(abs(y), c), y)
        else:
            m = math.hypot(x, y)
            if m < 1e-6:
                ox = oy = 0.0
            else:
                o = shape(min(1.0, m), c)
                if c['sq']:
                    q = max(abs(x), abs(y))
                    ox, oy = x / q * o, y / q * o
                else:
                    ox, oy = x / m * o, y / m * o
        if c['fuzz'] > 0 and math.hypot(ox - self.lx, oy - self.ly) < c['fuzz'] / 1000.0:
            return self.lx, self.ly
        self.lx, self.ly = ox, oy
        return ox, oy


def trigger(v, c):
    if c['tsm'] == 'Hair Trigger':
        return 1.0 if v > max(.02, c['dz'] / 100.0) else 0.0
    return shape(v, c)


STICK_NAMES = {'LS Up': ('l', 0, -1), 'LS Down': ('l', 0, 1), 'LS Left': ('l', -1, 0), 'LS Right': ('l', 1, 0),
               'RS Up': ('r', 0, -1), 'RS Down': ('r', 0, 1), 'RS Left': ('r', -1, 0), 'RS Right': ('r', 1, 0)}


def parse_macro_name(text):
    """What a macro step may press: a controller button, a stick direction, Key:Space, Scan:W, Mouse Left ..."""
    s = (text or '').strip()
    if s in OUT_NAMES or s in STICK_NAMES:
        return s
    for pre, kp in (('Key:', 'K:'), ('Scan:', 'KS:')):
        if s.startswith(pre) and s[len(pre):] in winput.KEYS:
            return kp + s[len(pre):]
    if s in winput.MOUSE_BTN or s in winput.WHEEL:
        return 'M:' + s
    return None


def macro_out(a, st, pressed, now, min_hold=5):
    """One macro for one frame. Steps: {'op':'press'|'wait','btns':[..],'ms':n}."""
    steps = a.get('steps', [])
    dur = lambda s: max(min_hold if s.get('op') == 'press' else 5, s.get('ms', 50)) / 1000.0   # presses last long enough for a game to see them
    total = sum(dur(s) for s in steps)
    if not steps or total <= 0:
        return {}
    down = a['src'] in pressed
    rise = down and not st.get('down', False)
    st['down'] = down
    mode = a.get('mode', 'Once')
    if mode == 'Toggle repeat':
        if rise:
            st['on'] = not st.get('on', False)
            st['t0'] = now
        active = st.get('on', False)
    elif mode == 'Repeat while held':
        if rise:
            st['t0'] = now
        active = down
    else:                                   # Once: play to the end even if you let go
        if rise:
            st['on'], st['t0'] = True, now
        active = st.get('on', False)
        if active and now - st['t0'] >= total:
            st['on'] = active = False
    st['active'] = bool(active and 't0' in st)
    if not active or 't0' not in st:
        return {}
    pos = (now - st['t0']) % total
    acc = 0.0
    for s in steps:
        acc += dur(s)
        if pos < acc:
            return {b: 1.0 for b in s.get('btns', [])} if s.get('op') == 'press' else {}
    return {}


def steps_to_events(steps):
    """Steps -> editor events: ['down'|'up', name] and ['wait', ms]."""
    ev, held = [], set()
    for s in steps:
        tgt = set(s.get('btns', [])) if s.get('op') == 'press' else set()
        for b in sorted(held - tgt):
            ev.append(['up', b])
        for b in sorted(tgt - held):
            ev.append(['down', b])
        held = tgt
        ev.append(['wait', int(s.get('ms', 50))])
    for b in sorted(held):
        ev.append(['up', b])
    return ev


def events_to_steps(ev, default_ms=30):
    """Editor events -> steps the engine plays. An event with no wait after it lasts default_ms."""
    steps, held, i = [], set(), 0

    def push(ms):
        btns = sorted(held)
        steps.append({'op': 'press' if btns else 'wait', 'btns': btns, 'ms': max(5, int(ms))})
    while i < len(ev):
        kind, val = ev[i]
        if kind == 'wait':
            push(val)
            i += 1
            continue
        if kind == 'down':
            held.add(val)
        else:
            held.discard(val)
        if i + 1 < len(ev) and ev[i + 1][0] == 'wait':
            push(ev[i + 1][1])
            i += 2
        else:
            push(default_ms)
            i += 1
    out = []
    for s in steps:
        if out and out[-1]['op'] == s['op'] and out[-1]['btns'] == s['btns']:
            out[-1]['ms'] += s['ms']
        else:
            out.append(s)
    return out


def rec_to_steps(rec):
    """rec = [(time, set of pressed buttons), ...] sampled while recording -> macro steps."""
    steps = []
    for i, (t, s) in enumerate(rec):
        dt = (rec[i + 1][0] - t) if i + 1 < len(rec) else 0.03
        ms = max(5, int(dt * 1000))
        btns = sorted(b for b in s if b in OUT_NAMES)
        op = 'press' if btns else 'wait'
        if steps and steps[-1]['op'] == op and steps[-1]['btns'] == btns:
            steps[-1]['ms'] += ms
        else:
            steps.append({'op': op, 'btns': btns, 'ms': ms})
    while steps and steps[0]['op'] == 'wait':
        steps.pop(0)
    while steps and steps[-1]['op'] == 'wait':
        steps.pop()
    return steps


def route(pressed, lt, rt, prof, now, mstate=None):
    """Apply layers, remaps, keyboard/mouse targets, turbo and macros. Returns {output: 0..1}.
    Keys starting with K:, KS:, M:, MM: are keyboard / mouse outputs."""
    out = {}
    cmap, smap = prof.get('map', {}), prof.get('smap', {})
    mstate = {} if mstate is None else mstate
    shift = any(cmap.get(s) == 'Shift' and s in pressed for s in SRC)
    quiet = set()                      # trigger buttons used by turbo / macros do not pass through
    names = []                         # macros that are running right now (for the overlay)
    for idx, a in enumerate(prof.get('actions', [])):
        if a.get('type') == 'Turbo' and a.get('src') in pressed:
            on = int(now * max(1.0, a.get('hz', 10)) * 2) % 2 == 0
            t = a.get('target', a['src'])
            out[t] = max(out.get(t, 0.0), 1.0 if on else 0.0)
            quiet.add(a['src'])
        elif a.get('type') == 'Macro':
            ms_ = mstate.setdefault(idx, {})
            for t, v in macro_out(a, ms_, pressed, now, prof['ot'].get('min_hold', 20.0)).items():
                out[t] = max(out.get(t, 0.0), v)
            if ms_.get('active'):
                names.append(a.get('name', 'macro'))
            quiet.add(a['src'])
    for s in SRC:
        if s == 'LT':
            v = lt
        elif s == 'RT':
            v = rt
        else:
            v = 1.0 if s in pressed else 0.0
        t = smap[s] if (shift and s in smap) else cmap.get(s, 'Default')
        if t == 'Shift' or s in quiet:
            continue
        isd = isinstance(t, dict)
        if isd and t.get('toggle'):
            st = mstate.setdefault('tg:' + s, {})
            down = v >= .5
            if down and not st.get('d', False):
                st['on'] = not st.get('on', False)
            st['d'] = down
            v = 1.0 if st.get('on') else 0.0
        if v <= 0 or t == 'Unbound':
            continue
        if isd:
            t = winput.prefix(t['k'], t.get('scan', 0))
        elif t == 'Default':
            t = s if s in OUT_NAMES else None
        if t:
            out[t] = max(out.get(t, 0.0), v)
    mstate['_names'] = names
    return out


# ---------------------------------------------------------------- reading controllers
_sdl = {}


def _setup_sdl(hidapi_xbox=True):
    os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
    os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
    os.environ['SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS'] = '1'
    os.environ['SDL_JOYSTICK_HIDAPI_XBOX'] = '1' if hidapi_xbox else '0'
    db = res('gamecontrollerdb.txt')
    if os.path.exists(db):
        os.environ['SDL_GAMECONTROLLERCONFIG_FILE'] = db
    import pygame
    from pygame._sdl2 import controller as sdlc
    pygame.display.init()
    pygame.joystick.init()
    sdlc.init()
    _sdl['pg'] = pygame
    _sdl['c'] = sdlc
    # SDL's own numbers (stable): the pygame module in some versions has no named constants.
    _sdl['btn'] = {'A': 0, 'B': 1, 'X': 2, 'Y': 3, 'View': 4, 'Guide': 5, 'Menu': 6, 'LS click': 7,
                   'RS click': 8, 'LB': 9, 'RB': 10, 'D-pad Up': 11, 'D-pad Down': 12, 'D-pad Left': 13,
                   'D-pad Right': 14, 'Share': 15, 'P1': 16, 'P2': 17, 'P3': 18, 'P4': 19, 'Touchpad': 20}
    _sdl['ax'] = (0, 1, 2, 3, 4, 5)   # left x, left y, right x, right y, left trigger, right trigger
    _sdl['ev_gc'] = getattr(pygame, 'CONTROLLERDEVICEADDED', 0x653)
    _sdl['ev_joy'] = getattr(pygame, 'JOYDEVICEADDED', 0x605)


def _clamp(v):
    return max(-1.0, min(1.0, v))


def kind_from_ids(vid, pid):
    if vid == 0x3537:
        return 'g7se'
    if vid == 0x045e:
        if pid in (0x028e, 0x028f, 0x02a1, 0x0719):
            return 'x360'
        if pid in (0x0b00, 0x0b05, 0x0b22):
            return 'elite'
        if pid == 0x02e3:
            return 'elite1'
        if pid in (0x0b12, 0x0b13, 0x0b20, 0x0b21):
            return 'series'
        return 'one'
    return None


class XI:
    """Windows' own XInput (what games use for Xbox / GameSir / most PC pads). No SDL needed."""
    ok = False
    dll = get = setv = ST = VIB = None
    BTN = {0x0001: 'D-pad Up', 0x0002: 'D-pad Down', 0x0004: 'D-pad Left', 0x0008: 'D-pad Right', 0x0010: 'Menu',
           0x0020: 'View', 0x0040: 'LS click', 0x0080: 'RS click', 0x0100: 'LB', 0x0200: 'RB', 0x0400: 'Guide',
           0x1000: 'A', 0x2000: 'B', 0x4000: 'X', 0x8000: 'Y'}

    @classmethod
    def load(cls):
        if cls.ok:
            return True
        if sys.platform != 'win32':
            return False
        try:
            import ctypes
            for n in ('xinput1_4', 'xinput1_3', 'xinput9_1_0'):
                try:
                    cls.dll = ctypes.WinDLL(n)
                    break
                except OSError:
                    continue
            else:
                return False

            class GP(ctypes.Structure):
                _fields_ = [('wButtons', ctypes.c_ushort), ('bLeftTrigger', ctypes.c_ubyte),
                            ('bRightTrigger', ctypes.c_ubyte), ('sThumbLX', ctypes.c_short),
                            ('sThumbLY', ctypes.c_short), ('sThumbRX', ctypes.c_short), ('sThumbRY', ctypes.c_short)]

            class ST(ctypes.Structure):
                _fields_ = [('dwPacketNumber', ctypes.c_uint32), ('Gamepad', GP)]

            class VIB(ctypes.Structure):
                _fields_ = [('wLeftMotorSpeed', ctypes.c_ushort), ('wRightMotorSpeed', ctypes.c_ushort)]
            cls.ST, cls.VIB = ST, VIB
            try:                                   # XInputGetStateEx (ordinal 100) also reports the Xbox button
                f = cls.dll[100]
            except Exception:
                f = cls.dll.XInputGetState
            f.argtypes, f.restype = [ctypes.c_uint32, ctypes.POINTER(ST)], ctypes.c_uint32
            cls.get = f
            cls.setv = cls.dll.XInputSetState
            cls.setv.argtypes, cls.setv.restype = [ctypes.c_uint32, ctypes.POINTER(VIB)], ctypes.c_uint32
            cls.ok = True
        except Exception:
            cls.ok = False
        return cls.ok

    @classmethod
    def read(cls, idx):
        """-> (buttons, lt 0-255, rt 0-255, lx, ly, rx, ry) or None when no controller is at that slot."""
        import ctypes
        st = cls.ST()
        if cls.get(idx, ctypes.byref(st)) != 0:
            return None
        g = st.Gamepad
        return (g.wButtons, g.bLeftTrigger, g.bRightTrigger, g.sThumbLX, g.sThumbLY, g.sThumbRX, g.sThumbRY)

    @classmethod
    def ids(cls, idx):
        """Vendor / product id (undocumented XInputGetCapabilitiesEx). None if unavailable."""
        try:
            import ctypes
            f = cls.dll[108]
            f.argtypes, f.restype = [ctypes.c_uint32] * 3 + [ctypes.c_void_p], ctypes.c_uint32
            buf = (ctypes.c_ubyte * 64)()
            if f(1, idx, 0, ctypes.addressof(buf)) == 0:
                return buf[20] | buf[21] << 8, buf[22] | buf[23] << 8
        except Exception:
            pass
        return None, None

    @classmethod
    def battery(cls, idx):
        """(type, level): type 1 = wired cable, 2/3 = battery (wireless / Bluetooth), 0xFF unknown."""
        try:
            import ctypes

            class BI(ctypes.Structure):
                _fields_ = [('t', ctypes.c_ubyte), ('l', ctypes.c_ubyte)]
            f = cls.dll.XInputGetBatteryInformation
            f.argtypes, f.restype = [ctypes.c_uint32, ctypes.c_ubyte, ctypes.POINTER(BI)], ctypes.c_uint32
            b = BI()
            if f(idx, 0, ctypes.byref(b)) == 0:
                return b.t, b.l
        except Exception:
            pass
        return None

    @classmethod
    def rumble(cls, idx, left, right):
        try:
            import ctypes
            v = cls.VIB(int(left), int(right))
            cls.setv(idx, ctypes.byref(v))
        except Exception:
            pass


class Pad:
    def conn_text(self):
        """'Wired (USB cable)' or 'Wireless / Bluetooth, battery full' (cached for 3 s)."""
        if time.time() < getattr(self, '_ct', 0):
            return self._conn
        self._ct = time.time() + 3.0
        self._conn = self._conn_now()
        return self._conn

    def _conn_now(self):
        try:
            lvl = str(self.rj.get_power_level()).lower()
        except Exception:
            return 'Connected'
        if lvl == 'wired':
            return 'Wired (USB cable)'
        if lvl in ('unknown', ''):
            return 'Connected'
        return 'Wireless / Bluetooth, battery %s' % lvl

    def __init__(self, name, ctrl=None, joy=None):
        self.name, self.c, self.j = name, ctrl, joy
        self.kind = kind_of(name)
        self.rum = (0, 0)
        self.idx, self.is_gc = -1, False
        self.rj, self.guid, self.vid, self.pid, self.prev_raw = None, '', None, None, None
        self.src = 'SDL'
        self.mstate = {}
        self.kbheld = set()
        self.stick_l, self.stick_r = Stick(), Stick()

    def attached(self):
        try:
            return bool(self.c.attached()) if self.c else bool(self.j.get_init())
        except Exception:
            return False

    def close(self):
        try:
            (self.c or self.j).quit()
        except Exception:
            pass

    def setup_raw(self):
        """Open the raw joystick view of this device (for the Input Test / learn-a-button features)."""
        try:
            self.rj = self.c.as_joystick() if self.c else self.j
            g = self.rj.get_guid()
            self.guid = g
            self.vid = int(g[10:12] + g[8:10], 16)
            self.pid = int(g[18:20] + g[16:18], 16)
        except Exception:
            pass
        self.kind = kind_of(self.name, self.vid)

    def raw_state(self):
        r = self.rj
        if r is None:
            return {'b': [], 'a': [], 'h': []}
        try:
            return {'b': [int(r.get_button(i)) for i in range(r.get_numbuttons())],
                    'a': [round(r.get_axis(i), 3) for i in range(r.get_numaxes())],
                    'h': [tuple(r.get_hat(i)) for i in range(r.get_numhats())]}
        except Exception:
            return {'b': [], 'a': [], 'h': []}

    def rumble(self, low, high, ms=5000):
        try:
            self.c.rumble(low, high, ms)
        except Exception:
            pass

    def stop_rumble(self):
        try:
            self.c.stop_rumble()
        except Exception:
            pass

    def read(self):
        if self.c:
            return self._read_gc()
        return self._read_raw()

    def _read_gc(self):
        g, a = self.c.get_button, self.c.get_axis
        pressed = set()
        for s, b in _sdl['btn'].items():
            try:
                if g(b):
                    pressed.add(s)
            except Exception:
                pass
        ax = _sdl['ax']
        lx, ly, rx, ry = (_clamp(a(ax[i]) / 32768.0) for i in range(4))
        lt = max(0.0, min(1.0, a(ax[4]) / 32767.0))
        rt = max(0.0, min(1.0, a(ax[5]) / 32767.0))
        return pressed, lx, ly, rx, ry, lt, rt

    def _read_raw(self):  # best guess for pads SDL does not know
        j = self.j
        n = j.get_numaxes()
        ax = lambda i: j.get_axis(i) if i < n else 0.0
        names = ['A', 'B', 'X', 'Y', 'LB', 'RB', 'View', 'Menu', 'LS click', 'RS click']
        nb = j.get_numbuttons()
        pressed = {names[i] for i in range(min(nb, 10)) if j.get_button(i)}
        if j.get_numhats():
            hx, hy = j.get_hat(0)
            if hy > 0: pressed.add('D-pad Up')
            if hy < 0: pressed.add('D-pad Down')
            if hx < 0: pressed.add('D-pad Left')
            if hx > 0: pressed.add('D-pad Right')
        lt = (ax(4) + 1) / 2 if n >= 6 else 0.0
        rt = (ax(5) + 1) / 2 if n >= 6 else 0.0
        return pressed, _clamp(ax(0)), _clamp(ax(1)), _clamp(ax(2)), _clamp(ax(3)), lt, rt


class XPad(Pad):
    """A controller read straight from Windows XInput."""

    def __init__(self, idx, vid=None, pid=None):
        super().__init__('Xbox Controller (XInput %d)' % (idx + 1))
        self.xi, self.vid, self.pid, self.src = idx, vid, pid, 'XInput'
        self.state, self.connected, self.rstop = None, True, 0.0
        self.guid = ('%04x:%04x' % (vid, pid)) if vid else ''
        self.kind = kind_from_ids(vid, pid) or 'one'
        if self.kind == 'g7se':
            self.name = 'GameSir G7 SE (XInput %d)' % (idx + 1)
        self.poll()

    def _conn_now(self):
        b = XI.battery(self.xi)
        if not b:
            return 'Connected'
        t, lv = b
        if t == 1:
            return 'Wired (USB cable)'
        if t in (2, 3):
            return 'Wireless / Bluetooth, battery %s' % ['empty', 'low', 'medium', 'full'][min(lv, 3)]
        return 'Connected'

    def poll(self):
        st = XI.read(self.xi)
        self.connected = st is not None
        self.state = st
        if self.rstop and time.time() > self.rstop:
            self.rstop = 0.0
            XI.rumble(self.xi, 0, 0)

    def attached(self):
        return self.connected

    def close(self):
        XI.rumble(self.xi, 0, 0)

    def rumble(self, low, high, ms=5000):
        XI.rumble(self.xi, low * 65535, high * 65535)
        self.rstop = time.time() + ms / 1000.0 if ms < 5000 else 0.0

    def stop_rumble(self):
        XI.rumble(self.xi, 0, 0)

    def read(self):
        b, lt, rt, lx, ly, rx, ry = self.state or (0, 0, 0, 0, 0, 0, 0)
        pressed = {n for m, n in XI.BTN.items() if b & m}
        return (pressed, _clamp(lx / 32768.0), _clamp(-ly / 32768.0), _clamp(rx / 32768.0), _clamp(-ry / 32768.0),
                lt / 255.0, rt / 255.0)

    def raw_state(self):
        b, lt, rt, lx, ly, rx, ry = self.state or (0, 0, 0, 0, 0, 0, 0)
        return {'b': [(b >> i) & 1 for i in range(16)],
                'a': [round(lx / 32768.0, 3), round(ly / 32768.0, 3), round(rx / 32768.0, 3), round(ry / 32768.0, 3),
                      round(lt / 255.0, 3), round(rt / 255.0, 3)], 'h': []}


# ---------------------------------------------------------------- virtual controller
class VPad:
    DS4_DPAD = {(1, 0, 0, 0): 'NORTH', (1, 0, 0, 1): 'NORTHEAST', (0, 0, 0, 1): 'EAST', (0, 1, 0, 1): 'SOUTHEAST',
                (0, 1, 0, 0): 'SOUTH', (0, 1, 1, 0): 'SOUTHWEST', (0, 0, 1, 0): 'WEST', (1, 0, 1, 0): 'NORTHWEST'}

    def __init__(self, kind, flip_ds4_y=False):
        import vgamepad as vg
        self.vg, self.kind, self.flip = vg, kind, flip_ds4_y
        self.rum = (0, 0)
        self.held = set()
        if kind == 'ds4':
            self.pad = vg.VDS4Gamepad()
            B = vg.DS4_BUTTONS
            self.bmap = {'A': B.DS4_BUTTON_CROSS, 'B': B.DS4_BUTTON_CIRCLE, 'X': B.DS4_BUTTON_SQUARE,
                         'Y': B.DS4_BUTTON_TRIANGLE, 'LB': B.DS4_BUTTON_SHOULDER_LEFT,
                         'RB': B.DS4_BUTTON_SHOULDER_RIGHT, 'View': B.DS4_BUTTON_SHARE,
                         'Menu': B.DS4_BUTTON_OPTIONS, 'LS click': B.DS4_BUTTON_THUMB_LEFT,
                         'RS click': B.DS4_BUTTON_THUMB_RIGHT}
        else:
            self.pad = vg.VX360Gamepad()
            X = vg.XUSB_BUTTON
            self.bmap = {'A': X.XUSB_GAMEPAD_A, 'B': X.XUSB_GAMEPAD_B, 'X': X.XUSB_GAMEPAD_X, 'Y': X.XUSB_GAMEPAD_Y,
                         'LB': X.XUSB_GAMEPAD_LEFT_SHOULDER, 'RB': X.XUSB_GAMEPAD_RIGHT_SHOULDER,
                         'View': X.XUSB_GAMEPAD_BACK, 'Menu': X.XUSB_GAMEPAD_START,
                         'LS click': X.XUSB_GAMEPAD_LEFT_THUMB, 'RS click': X.XUSB_GAMEPAD_RIGHT_THUMB,
                         'D-pad Up': X.XUSB_GAMEPAD_DPAD_UP, 'D-pad Down': X.XUSB_GAMEPAD_DPAD_DOWN,
                         'D-pad Left': X.XUSB_GAMEPAD_DPAD_LEFT, 'D-pad Right': X.XUSB_GAMEPAD_DPAD_RIGHT,
                         'Guide': X.XUSB_GAMEPAD_GUIDE}
        try:
            self.pad.register_notification(callback_function=self._cb)
        except Exception:
            pass

    def _cb(self, client, target, large, small, led, user):
        self.rum = (large, small)

    def send(self, out, lx, ly, rx, ry):
        """lx..ry in -1..1, y DOWN positive (SDL) - converted here."""
        p, vg = self.pad, self.vg
        for name, btn in self.bmap.items():
            on = out.get(name, 0.0) >= .5
            if on and name not in self.held:
                p.press_button(button=btn)
                self.held.add(name)
            elif not on and name in self.held:
                p.release_button(button=btn)
                self.held.discard(name)
        lt, rt = out.get('LT', 0.0), out.get('RT', 0.0)
        p.left_trigger_float(value_float=lt)
        p.right_trigger_float(value_float=rt)
        sy = 1.0 if (self.kind == 'ds4' and self.flip) else -1.0
        p.left_joystick_float(x_value_float=lx, y_value_float=sy * ly)
        p.right_joystick_float(x_value_float=rx, y_value_float=sy * ry)
        if self.kind == 'ds4':
            B = vg.DS4_BUTTONS
            for name, btn in (('LT', B.DS4_BUTTON_TRIGGER_LEFT), ('RT', B.DS4_BUTTON_TRIGGER_RIGHT)):
                on = out.get(name, 0.0) >= .5
                if on and name not in self.held:
                    p.press_button(button=btn)
                    self.held.add(name)
                elif not on and name in self.held:
                    p.release_button(button=btn)
                    self.held.discard(name)
            d = self.DS4_DPAD.get(tuple(int(out.get(k, 0) >= .5) for k in
                                         ('D-pad Up', 'D-pad Down', 'D-pad Left', 'D-pad Right')), 'NONE')
            p.directional_pad(direction=getattr(vg.DS4_DPAD_DIRECTIONS, 'DS4_BUTTON_DPAD_' + d))
            sp = vg.DS4_SPECIAL_BUTTONS.DS4_SPECIAL_BUTTON_PS
            if out.get('Guide', 0) >= .5 and 'Guide' not in self.held:
                p.press_special_button(special_button=sp)
                self.held.add('Guide')
            elif out.get('Guide', 0) < .5 and 'Guide' in self.held:
                p.release_special_button(special_button=sp)
                self.held.discard('Guide')
        p.update()

    def close(self):
        try:
            self.pad.reset()
            self.pad.update()
            self.pad.unregister_notification()
        except Exception:
            pass
        self.pad = None


# ---------------------------------------------------------------- engine thread
class Engine(threading.Thread):
    def __init__(self, provider, log, sdl_xbox=False):
        super().__init__(daemon=True)
        self.provider = provider          # provider(slot) -> (profile dict, output kind or None)
        self.log = log
        self.hidapi_xbox = sdl_xbox
        self.use_xi = (not sdl_xbox) and XI.load()
        self.xi_ignore, self.xi_before, self.xi_next = set(), set(), 0.0
        self.hz = 250
        self.flip_ds4_y = False
        self.alive = True
        self.pads = []
        self.vpads = {}
        self.vfail = {}
        self.suppress = 0.0
        self.rt = None
        self.vinfo = {'ok': None, 'error': ''}
        self.sdl_ok, self._seen = False, set()
        self.rawmap = {}          # {controller name: {target: {'b': index} or {'h': [hat, x, y]}}}
        self.learn = None         # target name while 'learn a button' is waiting
        self.learned = None       # (controller name, target, spec) once a press was seen
        self.snap = {'pads': [], 'hz': 0, 'error': ''}

    def stop(self):
        self.alive = False

    def test_rumble(self, slot, heavy, light):
        self.rt = (slot, heavy, light)

    def _deliver(self, pad, kb, speed, dt, active):
        if not active:
            kb = set()
        for k in kb - pad.kbheld:
            winput.press(k)
        for k in pad.kbheld - kb:
            winput.release(k)
        for k in kb:
            if k.startswith('MM:'):
                winput.move(k, speed * dt)
        pad.kbheld = kb

    # -- device handling
    def _add(self, idx, is_gc):
        if time.time() < self.suppress:
            self.log('Ignored a new device that appeared while the virtual controller was starting (that is our own).')
            return
        pg, S = _sdl['pg'], _sdl['c']
        if any(p.idx == idx and p.is_gc == is_gc for p in self.pads):
            return
        try:
            if is_gc:
                name = S.name_forindex(idx) or 'Controller'
                c = S.Controller(idx)
                pad = Pad(name, ctrl=c)
            else:
                j = pg.joystick.Joystick(idx)
                pad = Pad(j.get_name(), joy=j)
        except Exception as e:
            self.log('Could not open controller %s: %r' % (idx, e))
            return
        pad.idx, pad.is_gc = idx, is_gc
        pad.setup_raw()
        if self.use_xi and pad.guid.startswith('78696e707574'):      # an XInput pad: we read it natively instead
            pad.close()
            return
        self.pads.append(pad)
        self.log('Controller connected: %s (%s)' % (pad.name, pad.kind))

    def _events(self):
        if self.sdl_ok:
            pg, S = _sdl['pg'], _sdl['c']
            for ev in pg.event.get():
                if ev.type == _sdl['ev_gc']:
                    self._add(ev.device_index, True)
                elif ev.type == _sdl['ev_joy'] and not S.is_controller(ev.device_index):
                    self._add(ev.device_index, False)
        for p in list(self.pads):
            if not p.attached():
                self.pads.remove(p)
                for k in p.kbheld:
                    winput.release(k)
                p.close()
                self.log('Controller removed: %s' % p.name)

    def selftest(self):
        """Make a throwaway virtual Xbox 360 pad, push buttons / a stick / a trigger into it and read them
        back through Windows XInput - exactly what a game does. Proves the driver + virtual pad work."""
        res = {'driver': False, 'seen': False, 'works': False, 'error': '', 'index': None}
        if not (self.use_xi or XI.load()):
            res['error'] = 'XInput is not available on this system'
            return res
        try:
            self.suppress = time.time() + 6.0
            self.xi_before = {p.xi for p in self.pads if isinstance(p, XPad)}
            vp = VPad('x360')
        except Exception as ex:
            res['error'] = repr(ex)
            return res
        res['driver'] = True
        try:
            idx = None
            try:
                idx = vp.pad.get_index()
                self.xi_ignore.add(idx)
            except Exception:
                pass
            test = {'A': 1.0, 'RT': 1.0}
            t0 = time.time()
            while time.time() - t0 < 3.0:
                vp.send(test, 1.0, 0.0, 0.0, 0.0)
                cand = [idx] if idx is not None else [i for i in range(4) if i not in self.xi_before]
                for i in cand:
                    st = XI.read(i)
                    if st is not None:
                        res['seen'], res['index'] = True, i
                        self.xi_ignore.add(i)
                        if (st[0] & 0x1000) and st[2] > 200 and st[3] > 30000:
                            res['works'] = True
                            return res
                time.sleep(0.05)
            return res
        finally:
            vp.close()

    def _scan_xinput(self):
        known = {p.xi for p in self.pads if isinstance(p, XPad)}
        for idx in range(4):
            st = XI.read(idx)
            if idx in self.xi_ignore:
                if st is None:
                    self.xi_ignore.discard(idx)
                continue
            if idx in known or st is None:
                continue
            if time.time() < self.suppress and idx not in self.xi_before:      # that is our own virtual pad
                self.xi_ignore.add(idx)
                continue
            vid, pid = XI.ids(idx)
            pad = XPad(idx, vid, pid)
            self.pads.append(pad)
            self.log('Controller connected: %s (%s) via Windows XInput%s' % (
                pad.name, pad.kind, (' [%04x:%04x]' % (vid, pid)) if vid else ''))

    def _learned_pressed(self, pad, raw):
        out = set()
        for tgt, sp in self.rawmap.get(pad.name, {}).items():
            if 'b' in sp and sp['b'] < len(raw['b']) and raw['b'][sp['b']]:
                out.add(tgt)
            elif 'h' in sp and sp['h'][0] < len(raw['h']) and tuple(raw['h'][sp['h'][0]]) == tuple(sp['h'][1:]):
                out.add(tgt)
        return out

    def _learn_check(self, pad, raw):
        prev, pad.prev_raw = pad.prev_raw, raw
        if not self.learn or prev is None:
            return
        for i, v in enumerate(raw['b']):
            if v and i < len(prev['b']) and not prev['b'][i]:
                self.learned = (pad.name, self.learn, {'b': i})
                self.learn = None
                return
        for hi, h in enumerate(raw['h']):
            if h != (0, 0) and hi < len(prev['h']) and prev['h'][hi] != h:
                self.learned = (pad.name, self.learn, {'h': [hi, h[0], h[1]]})
                self.learn = None
                return

    def _vpad_for(self, slot, want):
        vp = self.vpads.get(slot)
        if vp and (want is None or vp.kind != want):
            vp.close()
            self.vpads.pop(slot)
            vp = None
            self.log('Virtual controller for slot %d stopped.' % (slot + 1))
        if want and not vp and time.time() > self.vfail.get(slot, 0):
            try:
                self.suppress = time.time() + 3.0
                self.xi_before = {p.xi for p in self.pads if isinstance(p, XPad)}
                vp = VPad(want, self.flip_ds4_y)
                try:
                    self.xi_ignore.add(vp.pad.get_index())
                except Exception:
                    pass
                self.vpads[slot] = vp
                self.vinfo = {'ok': True, 'error': ''}
                self.log('Virtual %s controller started for slot %d.' % ('DualShock 4' if want == 'ds4' else 'Xbox 360', slot + 1))
            except Exception as e:
                self.vfail[slot] = time.time() + 5
                self.vinfo = {'ok': False, 'error': repr(e)}
                self.log('Could not start the virtual controller: %r - is the driver installed? Settings tab > Install controller driver' % e)
        return vp

    # -- main loop
    def _guard(self, fn, *a):
        """Run a step; one broken step must never stop the whole engine."""
        try:
            return fn(*a)
        except Exception as ex:
            key = '%s:%r' % (getattr(fn, '__name__', 'step'), ex)
            if key not in self._seen:
                self._seen.add(key)
                self.log('Problem in %s: %r' % (getattr(fn, '__name__', 'step'), ex))

    def run(self):
        try:
            try:
                _setup_sdl(self.hidapi_xbox)
                self.sdl_ok = True
            except Exception:
                self.log('SDL could not start, so PlayStation / Switch / other pads are unavailable. '
                         'Xbox-style pads still work through Windows XInput.\n' + traceback.format_exc())
                if not self.use_xi:
                    self.use_xi = XI.load()
            if self.sdl_ok:
                try:                           # pads that were already plugged in before we started
                    pg, S = _sdl['pg'], _sdl['c']
                    for i in range(pg.joystick.get_count()):
                        self._add(i, bool(S.is_controller(i)))
                except Exception as e:
                    self.log('Startup scan: %r' % e)
            if sys.platform == 'win32':
                try:
                    import ctypes
                    ctypes.windll.winmm.timeBeginPeriod(1)
                except Exception:
                    pass
            self._loop()
        except Exception:
            self.snap = {'pads': [], 'hz': 0, 'error': traceback.format_exc()}
            self.log('Engine stopped with an error:\n' + traceback.format_exc())

    def _loop(self):
        nxt = time.perf_counter()
        n, t0 = 0, nxt
        hz_now = 0
        while self.alive:
            now = time.perf_counter()
            self._guard(self._events)
            if self.use_xi:
                if time.time() >= self.xi_next:
                    self.xi_next = time.time() + 1.0
                    self._guard(self._scan_xinput)
                for p in self.pads:
                    if isinstance(p, XPad):
                        self._guard(p.poll)
            snaps = []
            for slot, pad in enumerate(self.pads[:4]):
                try:
                    pressed, lx, ly, rx, ry, lt, rt = pad.read()
                    raw = pad.raw_state()
                    pressed = pressed | self._learned_pressed(pad, raw)
                    self._learn_check(pad, raw)
                    prof, want = self.provider(slot)
                    ox, oy = pad.stick_l.process(lx, ly, prof['ls'], now)
                    px, py = pad.stick_r.process(rx, ry, prof['rs'], now)
                    plt, prt = trigger(lt, prof['l2']), trigger(rt, prof['r2'])
                    dt = 1.0 / max(30, self.hz)
                    speed = prof['ot'].get('mouse', 1500.0)
                    if want:
                        if prof['ls'].get('om') == 'Mouse':
                            winput.move_xy(ox * speed * dt, oy * speed * dt)
                        if prof['rs'].get('om') == 'Mouse':
                            winput.move_xy(px * speed * dt, py * speed * dt)
                    if prof['ls'].get('om') == 'Mouse':
                        ox = oy = 0.0
                    if prof['rs'].get('om') == 'Mouse':
                        px = py = 0.0
                    out = route(pressed, plt, prt, prof, now, pad.mstate)
                    for k, v in out.items():                 # macro steps that push a stick in a direction
                        sd = STICK_NAMES.get(k)
                        if sd and v >= .5:
                            if sd[0] == 'l':
                                ox, oy = (sd[1] or ox), (sd[2] or oy)
                            else:
                                px, py = (sd[1] or px), (sd[2] or py)
                    kb = {k for k, v in out.items() if ':' in k and v >= .5}
                    self._deliver(pad, kb, speed, dt, bool(want))
                    out = {k: v for k, v in out.items() if ':' not in k}
                    sent = {'btn': sorted(k for k, v in out.items() if v >= .5 and k in OUT_NAMES and k not in ('LT', 'RT')),
                            'lt': out.get('LT', 0.0), 'rt': out.get('RT', 0.0), 'sticks': (ox, oy, px, py),
                            'keys': sorted(kb), 'macros': list(pad.mstate.get('_names', []))}
                    if self.rt and self.rt[0] == slot:
                        pad.rumble(self.rt[1], self.rt[2], 600)
                        self.rt = None
                    vp = self._vpad_for(slot, want)
                    if vp:
                        vp.send(out, ox, oy, px, py)
                        if vp.rum != pad.rum:
                            pad.rum = vp.rum
                            k = prof['ot']['rumble'] / 100.0
                            if vp.rum == (0, 0):
                                pad.stop_rumble()
                            else:
                                pad.rumble(min(1.0, vp.rum[0] / 255.0 * k), min(1.0, vp.rum[1] / 255.0 * k))
                    diag = {'guid': pad.guid, 'vid': pad.vid, 'pid': pad.pid, 'mapped': bool(pad.c) or pad.src == 'XInput', 'raw': raw}
                    snaps.append({'slot': slot, 'name': pad.name, 'kind': pad.kind, 'src': pad.src, 'conn': pad.conn_text(), 'pressed': pressed, 'diag': diag,
                                  'raw': (lx, ly, rx, ry, lt, rt), 'proc': (ox, oy, px, py, plt, prt),
                                  'out': bool(vp), 'sent': sent})
                except Exception as e:
                    self.log('Error reading %s: %r' % (pad.name, e))
            for slot in range(4):                  # real pad missing (e.g. Bluetooth -> cable swap): keep the virtual
                if slot >= len(self.pads):         # pad alive and neutral so Steam / the game never see it vanish
                    try:
                        prof, want = self.provider(slot)
                    except Exception:
                        continue
                    if want:
                        vp = self._vpad_for(slot, want)
                        if vp:
                            vp.send({}, 0.0, 0.0, 0.0, 0.0)
                    elif slot in self.vpads:
                        self.vpads.pop(slot).close()
            n += 1
            if now - t0 >= 1.0:
                hz_now, n, t0 = n / (now - t0), 0, now
            self.snap = {'pads': snaps, 'hz': hz_now, 'error': '', 'sdl': self.sdl_ok, 'xi': self.use_xi}
            period = 1.0 / max(30, self.hz)
            nxt += period
            d = nxt - time.perf_counter()
            if d > 0.002:
                time.sleep(d - 0.0015)
            while time.perf_counter() < nxt:
                pass
            if time.perf_counter() - nxt > 0.1:
                nxt = time.perf_counter()
        for p in self.pads:
            for k in p.kbheld:
                winput.release(k)
        for vp in self.vpads.values():
            vp.close()
