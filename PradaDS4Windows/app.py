"""Prada DS4Windows - GUI. Run with run.bat (or: python app.py)."""
import colorsys
import json
import math
import os
import queue
import subprocess
import threading
import sys
import time
import ctypes
import tkinter as tk
from tkinter import colorchooser, font as tkfont, simpledialog, ttk

from PIL import Image, ImageDraw, ImageFilter, ImageTk

import engine as E

try:                                   # crisp text and widgets on 4K / scaled screens
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


class hidhide:
    """HidHide helper (built in, so no extra file is needed). Hides your real controller from games."""
    CANDIDATES = [r'C:\Program Files\Nefarius Software Solutions\HidHide\x64\HidHideCLI.exe',
                  r'C:\Program Files\Nefarius Software Solutions\HidHide\HidHideCLI.exe']

    @staticmethod
    def cli():
        for p in hidhide.CANDIDATES:
            if os.path.exists(p):
                return p
        return None

    @staticmethod
    def installed():
        return hidhide.cli() is not None

    @staticmethod
    def run(*args):
        c = hidhide.cli()
        if not c:
            return None, 'HidHide is not installed'
        try:
            r = subprocess.run([c] + list(args), capture_output=True, text=True, timeout=10,
                               creationflags=0x08000000 if sys.platform == 'win32' else 0)
            return r.returncode, (r.stdout or '') + (r.stderr or '')
        except Exception as e:
            return None, repr(e)

    @staticmethod
    def cloak_on():
        rc, out = hidhide.run('--cloak-state')
        if rc is None:
            return None
        o = out.strip().lower()
        return o.startswith('true') or o.startswith('on') or ' true' in o

    @staticmethod
    def set_cloak(on):
        return hidhide.run('--cloak-on' if on else '--cloak-off')

    @staticmethod
    def app_registered(path):
        rc, out = hidhide.run('--app-list')
        return rc is not None and path.lower() in out.lower()

    @staticmethod
    def register_app(path):
        return hidhide.run('--app-reg', path)

VERSION = '1.0.0'
DATA = os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), 'PradaDS4Windows')
os.makedirs(DATA, exist_ok=True)
CFG_FILE = os.path.join(DATA, 'config.json')
PRESET_FILE = os.path.join(DATA, 'macro_presets.json')
PRF_FILE = os.path.join(DATA, 'profiles.json')
HOT = json.load(open(E.res('assets/hotspots.json')))

KINDS = {'x360': 'Xbox 360 Controller', 'one': 'Xbox One Controller', 'series': 'Xbox Series X|S Controller',
         'elite1': 'Xbox Elite Series 1 Controller', 'elite': 'Xbox Elite Series 2 Controller',
         'ds4': 'PlayStation DualShock 4', 'ds5': 'PlayStation DualSense (PS5)', 'edge': 'DualSense Edge',
         'switch': 'Switch Pro Controller', 'g7se': 'GameSir G7 SE'}
OUT_LABEL = {'x360': 'Xbox 360', 'ds4': 'DualShock 4'}
LABEL_OUT = {v: k for k, v in OUT_LABEL.items()}
PRESETS = {'Default': {}, 'Competitive': dict(dz=8.0, adz=5.0, curve='Enhanced Precision'),
           'Precision aim': dict(dz=6.0, sens=.6, curve='Quadratic'), 'Smooth': dict(dz=10.0, curve='Cubic', sens=.9),
           'GameSir G7 SE (Hall effect)': dict(dz=2.0, adz=0.0, curve='Linear')}

STICK = [('om', 'Output Mode', 's', ['Controls', 'Mouse']), ('dzt', 'Dead Zone Type', 's', ['Radial', 'Axial']), ('dz', 'Dead Zone', 'r', 0, 100, .1),
         ('mz', 'Max Zone', 'r', 0, 100, .1), ('adz', 'Anti-dead Zone', 'r', 0, 100, .1),
         ('mo', 'Max Output', 'r', 0, 100, .1), ('vs', 'Vertical Scale', 'r', 0, 200, .1),
         ('sens', 'Sensitivity', 'r', .1, 2, .01), ('curve', 'Output Curve', 's', E.CURVES),
         ('exp', 'Custom Curve Power', 'r', .3, 3, .05), ('sq', 'Square Stick', 'c'),
         ('rot', 'Rotation', 'r', -180, 180, .1), ('fuzz', 'Fuzz', 'r', 0, 100, .1), ('asb', 'Anti-snapback', 'c'),
         ('asbd', 'Anti-snapback Delta', 'r', 0, 300, 1), ('asbt', 'Anti-snapback Timing (ms)', 'r', 0, 100, 1),
         ('xo', 'X Axis Offset', 'r', -50, 50, .1), ('yo', 'Y Axis Offset', 'r', -50, 50, .1),
         ('inv', 'Invert Y', 'c')]
TRIG = [('dz', 'Dead Zone', 'r', 0, 100, .1), ('mz', 'Max Zone', 'r', 0, 100, .1),
        ('adz', 'Anti-dead Zone', 'r', 0, 100, .1), ('mo', 'Max Output', 'r', 0, 100, .1),
        ('sens', 'Sensitivity', 'r', .1, 2, .01), ('curve', 'Output Curve', 's', E.CURVES),
        ('exp', 'Custom Curve Power', 'r', .3, 3, .05), ('tsm', 'Two Stage Mode', 's', ['Disabled', 'Hair Trigger'])]


# ------------------------------------------------------------------ themes
def hexc(h, s, l):
    r, g, b = colorsys.hls_to_rgb(h / 360.0, l / 100.0, s / 100.0)
    return '#%02x%02x%02x' % (int(r * 255), int(g * 255), int(b * 255))


def T(bg, pn, ln, tx, mu, ac, at):
    return dict(bg=bg, pn=pn, ln=ln, tx=tx, mu=mu, ac=ac, at=at)


THEMES = {
    'Green & black': T('#000000', '#0b0f0b', '#243024', '#e8efe8', '#7d887d', '#b6f23a', '#10150a'),
    'Blue & black': T('#000000', '#0e1420', '#1c2a42', '#e6eefc', '#7a8aa6', '#3ea0ff', '#04101f'),
    'NVIDIA white & green': T('#ffffff', '#f2f2f2', '#d0d0d0', '#1a1a1a', '#5e5e5e', '#76b900', '#000000'),
    'Damascus red & blue': T('#0a1030', '#0d1647', '#3b4fb0', '#f2f4ff', '#a9b6ee', '#ff4a4a', '#ffffff'),
    'Red & black': T('#000000', '#181010', '#321a1a', '#f5e8e8', '#8d7070', '#ff3b3b', '#140404'),
    'Purple & black': T('#000000', '#150f21', '#2a1d45', '#efe9fb', '#8b7fa8', '#a66bff', '#10061f'),
    'Orange & black': T('#000000', '#1a120a', '#36230f', '#f8eee3', '#96806a', '#ff8a1f', '#170a00'),
    'Pink & black': T('#000000', '#1b0f17', '#3a1c30', '#fbe9f4', '#98748a', '#ff4fb0', '#1a0412'),
    'Ice cyan & black': T('#000000', '#0d1a1f', '#173640', '#e6f7fb', '#6f9099', '#3de0ff', '#001419'),
    'Gold & black': T('#17150f', '#201c12', '#5a5140', '#f1e9d4', '#b5a882', '#d9a93f', '#1b1405'),
    'Forest camo': T('#1c2414', '#232d19', '#4a5a34', '#eaf0dc', '#9db085', '#8bc34a', '#0d1405'),
}
for _n, _h, _s, _l, _d in [('Pink', 330, 85, 46, 0), ('Red', 0, 78, 40, 0), ('Orange', 27, 95, 50, 1),
                           ('Yellow', 52, 95, 52, 1), ('Lime', 85, 70, 46, 1), ('Green', 140, 70, 30, 0),
                           ('Teal', 175, 80, 26, 0), ('Cyan', 190, 90, 45, 1), ('Blue', 215, 85, 42, 0),
                           ('Indigo', 245, 65, 40, 0), ('Purple', 280, 60, 38, 0), ('Magenta', 310, 80, 38, 0),
                           ('Brown', 25, 45, 24, 0), ('Gray', 220, 5, 28, 0)]:
    _tx = hexc(_h, 60, 8) if _d else '#ffffff'
    _mu = hexc(_h, 50, 20) if _d else hexc(_h, 40, 88)
    THEMES['Solid ' + _n] = T(hexc(_h, _s, _l), hexc(_h, _s, _l - 7),
                              hexc(_h, _s, _l - 20) if _d else hexc(_h, _s, min(_l + 16, 70)), _tx, _mu, _tx,
                              hexc(_h, _s, _l))
def hex2rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, k):
    x, y = hex2rgb(a), hex2rgb(b)
    return '#%02x%02x%02x' % tuple(int(x[i] * (1 - k) + y[i] * k) for i in range(3))


def map_label(v):
    if isinstance(v, dict):
        return v['k'] + (' (toggle)' if v.get('toggle') else '') + (' [scan code]' if v.get('scan') else '')
    return str(v)


THEMES['Solid Black'] = T('#050505', '#111111', '#2c2c2c', '#f2f2f2', '#8a8a8a', '#ffffff', '#000000')

for _n, _t in THEMES.items():             # not-too-black: soft charcoal instead of pure black
    if _n.endswith('& black'):
        _t['bg'], _t['pn'], _t['ln'] = '#15181c', '#1e2227', mix(_t['ln'], '#4b525c', .55)


def lb_color(lb, t):
    k = lb['bright'] / 100.0
    if lb['mode'] == 'Off' or k <= 0:
        return None
    if lb['mode'] == 'Rainbow':
        r, g, b = colorsys.hsv_to_rgb((t * 1000 * lb['speed'] / 40.0 % 360) / 360.0, 1, k)
    else:
        if lb['mode'] == 'Pulse':
            k *= .55 + .45 * math.sin(t * lb['speed'] / 4.0)
        r, g, b = lb['r'] * k / 255.0, lb['g'] * k / 255.0, lb['b'] * k / 255.0
    return '#%02x%02x%02x' % (int(r * 255), int(g * 255), int(b * 255))


# ------------------------------------------------------------------ widgets
class Pic(tk.Canvas):
    """Controller photo with soft glowing hover / press highlights (like the web version)."""

    def __init__(self, master, app, width=420, on_click=None):
        super().__init__(master, width=width, height=10, highlightthickness=0, bg=app.theme()['pn'])
        self.app, self.W, self.on_click = app, width, on_click
        self.kind, self.hot, self.hover, self.cache, self.gl = None, [], None, None, {}
        self.pressed, self.sticks, self.lbcol = set(), (0, 0, 0, 0), None
        app.pics.append(self)
        self.bind('<Motion>', self._motion)
        self.bind('<Leave>', lambda e: self._set_hover(None))
        self.bind('<Button-1>', self._click)

    def load(self, kind, force=False):
        if kind == self.kind and not force:
            return
        th = self.app.theme()
        self.kind, self.hot, self.cache, self.hover = kind, [], None, None
        self.configure(bg=th['pn'])
        self.delete('all')
        path = E.res('assets/%s.jpg' % kind)
        if not os.path.exists(path):
            self.configure(height=int(self.W * .6))
            self.create_text(self.W // 2, int(self.W * .3), text='%s\n(no photo yet)' % KINDS.get(kind, kind),
                             fill=th['mu'], justify='center', font=('Segoe UI', 12))
            return
        im = Image.open(path).convert('RGB')
        lut = []
        for c in hex2rgb(th['pn']):                      # lift the photo's black to the window colour
            lut += [int(c + v * (255 - c) / 255.0) for v in range(256)]
        im = im.point(lut)
        self.H = int(self.W * im.height / im.width)
        self.configure(height=self.H)
        self.photo = ImageTk.PhotoImage(im.resize((self.W, self.H), Image.LANCZOS))
        self.create_image(0, 0, image=self.photo, anchor='nw')
        for i, name, x, y, d, *r in HOT['HS'][kind]:
            w = max(d / 100.0 * self.W, self.app.sc(16))
            h = max(w * (r[0] if r else 1), self.app.sc(14))
            self.hot.append((i, name, x / 100.0 * self.W, y / 100.0 * self.H, w, h, E.src_of(kind, i)))

    def _glow(self, w, h, col, level):
        key = (int(w), int(h), col, level)
        if key not in self.gl:
            pad = int(max(w, h) * .6) + 8
            W, H = int(w) + 2 * pad, int(h) + 2 * pad
            rgb = hex2rgb(col)
            layer = Image.new('RGBA', (W, H), rgb + (0,))
            ImageDraw.Draw(layer).ellipse([pad, pad, pad + w, pad + h], fill=rgb + ((235 if level > 1 else 150),))
            glow = layer.filter(ImageFilter.GaussianBlur(pad * .38))
            ring = Image.new('RGBA', (W, H), rgb + (0,))
            ImageDraw.Draw(ring).ellipse([pad, pad, pad + w, pad + h], fill=rgb + ((185 if level > 1 else 75),),
                                         outline=rgb + (255,), width=max(2, int(2 * self.app.ui)))
            self.gl[key] = ImageTk.PhotoImage(Image.alpha_composite(glow, ring))
        return self.gl[key]

    def _find(self, x, y):
        best = None
        for hp in self.hot:
            i, name, cx, cy, w, h, src = hp
            if ((x - cx) / (w / 2.0)) ** 2 + ((y - cy) / (h / 2.0)) ** 2 <= 1:
                if best is None or w * h < best[4] * best[5]:
                    best = hp
        return best

    def _motion(self, e):
        hp = self._find(e.x, e.y)
        if hp is not self.hover:
            self._set_hover(hp)

    def _set_hover(self, hp):
        self.hover = hp
        self.configure(cursor='hand2' if hp else '')
        self.draw()

    def _click(self, e):
        hp = self._find(e.x, e.y)
        if hp and self.on_click:
            self.on_click(hp[6], hp[1])

    def update_state(self, pressed, sticks, lbcol):
        key = (frozenset(pressed), tuple(round(s * 12) for s in sticks), lbcol)
        if key != self.cache:
            self.cache = key
            self.pressed, self.sticks, self.lbcol = pressed, sticks, lbcol
            self.draw()

    def draw(self):
        self.delete('hl')
        if not self.hot:
            return
        th = self.app.theme()
        acc = th['ac']
        for i, name, cx, cy, w, h, src in self.hot:
            if src and src in self.pressed:
                self.create_image(cx, cy, image=self._glow(w, h, acc, 2), tags='hl')
            if i in (10, 11):
                s = self.sticks
                ox, oy = (s[0], s[1]) if i == 10 else (s[2], s[3])
                r = self.app.sc(7)
                px, py = cx + ox * w * .45, cy + oy * h * .45
                if (ox * ox + oy * oy) ** .5 > .12:
                    self.create_image(px, py, image=self._glow(r * 2.6, r * 2.6, acc, 2), tags='hl')
                self.create_oval(px - r, py - r, px + r, py + r, fill=acc, outline=th['bg'], width=2, tags='hl')
        for ov in HOT['LBO'].get(self.kind, []):
            x, y, w, *hh = ov
            ow = w / 100.0 * self.W
            oh = hh[0] / 100.0 * self.H if hh else ow
            if self.lbcol:
                self.create_oval(x / 100.0 * self.W - ow / 2, y / 100.0 * self.H - oh / 2,
                                 x / 100.0 * self.W + ow / 2, y / 100.0 * self.H + oh / 2,
                                 outline=self.lbcol, width=3, tags='hl')
        if self.hover:
            i, name, cx, cy, w, h, src = self.hover
            self.create_image(cx, cy, image=self._glow(w, h, acc, 1), tags='hl')
            f = ('Segoe UI', 12, 'bold')
            self.create_text(self.W // 2 + 1, self.app.sc(16) + 1, text=name, fill='#000000', font=f, tags='hl')
            self.create_text(self.W // 2, self.app.sc(16), text=name, fill=acc, font=f, tags='hl')


class Slider(ttk.Frame):
    def __init__(self, master, label, store, key, lo, hi, step):
        super().__init__(master)
        self.store, self.key, self.lo, self.hi, self.step = store, key, lo, hi, step
        self.fmt = '%.0f' if step >= 1 else ('%.1f' if step >= .1 else '%.2f')
        self.var = tk.DoubleVar(value=store[key])
        self.columnconfigure(1, weight=1)
        ttk.Label(self, text=label, width=24).grid(row=0, column=0, sticky='w')
        self.sc = ttk.Scale(self, from_=lo, to=hi, orient='horizontal', variable=self.var, command=self._scale)
        self.sc.grid(row=0, column=1, sticky='ew', padx=6)
        self.sp = ttk.Spinbox(self, from_=lo, to=hi, increment=step, width=8, command=self._spin)
        self.sp.grid(row=0, column=2)
        self.sp.set(self.fmt % store[key])
        self.sp.bind('<Return>', lambda e: self._spin())
        self.sp.bind('<FocusOut>', lambda e: self._spin())

    def _scale(self, v):
        val = round(float(v) / self.step) * self.step
        self.store[self.key] = round(val, 4)
        self.sp.set(self.fmt % val)

    def _spin(self):
        try:
            val = max(self.lo, min(self.hi, float(self.sp.get())))
        except ValueError:
            val = self.store[self.key]
        self.store[self.key] = val
        self.var.set(val)
        self.sp.set(self.fmt % val)


class Scroll(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.cv = tk.Canvas(self, highlightthickness=0)
        sb = ttk.Scrollbar(self, orient='vertical', command=self.cv.yview)
        self.inner = ttk.Frame(self.cv)
        self.inner.bind('<Configure>', lambda e: self.cv.configure(scrollregion=self.cv.bbox('all')))
        self.win = self.cv.create_window((0, 0), window=self.inner, anchor='nw')
        self.cv.configure(yscrollcommand=sb.set)
        self.cv.bind('<Configure>', lambda e: self.cv.itemconfigure(self.win, width=e.width))
        self.cv.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        self.cv.bind('<Enter>', lambda e: self.cv.bind_all('<MouseWheel>', self._wheel))
        self.cv.bind('<Leave>', lambda e: self.cv.unbind_all('<MouseWheel>'))
        app.canv.append(self.cv)

    def _wheel(self, e):
        self.cv.yview_scroll(int(-e.delta / 120), 'units')


# ------------------------------------------------------------------ app
KEYROWS = [['Esc'] + ['F%d' % i for i in range(1, 13)],
           ['`'] + list('1234567890-=') + ['BkSpace'],
           ['Tab'] + list('QWERTYUIOP[]\\'),
           ['Caps'] + list("ASDFGHJKL;'") + ['Enter'],
           ['LShift'] + list('ZXCVBNM,./') + ['RShift'],
           ['LCtrl', 'LWin', 'LAlt', 'Space', 'RAlt', 'RWin', 'RCtrl']]
KEYW = {'BkSpace': 8, 'Tab': 5, 'Caps': 6, 'Enter': 7, 'LShift': 9, 'RShift': 9, 'Space': 22, 'LCtrl': 6, 'RCtrl': 6,
        'LWin': 5, 'RWin': 5, 'LAlt': 5, 'RAlt': 5, 'Esc': 4}
DISP = {'Mouse Left': 'L Click', 'Mouse Middle': 'M Click', 'Mouse Right': 'R Click', 'Mouse X1': 'X1',
        'Mouse X2': 'X2', 'Wheel Up': 'Wheel Up', 'Wheel Down': 'Wheel Dn', 'Mouse Move Up': 'Move Up',
        'Mouse Move Down': 'Move Dn', 'Mouse Move Left': 'Move L', 'Mouse Move Right': 'Move R',
        'Play/Pause': 'Play', 'Vol+': 'Vol +', 'Vol-': 'Vol -', 'NumLock': 'Num', 'NumEnter': 'Enter',
        'Num+': '+', 'Num-': '-', 'Num*': '*', 'Num/': '/', 'Num.': '.', 'Prev': 'Prev', 'Next': 'Next'}


class ActionDialog(tk.Toplevel):
    """DS4Windows-style 'Select action for ...' window."""

    def __init__(self, app, src, label):
        super().__init__(app)
        self.app, self.src, self.label = app, src, label
        sc = app.sc
        self.title('Select action for %s' % label)
        self.configure(bg=app.theme()['bg'])
        self.geometry('%dx%d' % (min(sc(1400), self.winfo_screenwidth() - 40), min(sc(940), self.winfo_screenheight() - 80)))
        self.transient(app)
        self.layer, self.scan, self.tog = tk.StringVar(value='Regular'), tk.IntVar(), tk.IntVar()
        self.rum = {'heavy': 0.0, 'light': 0.0}
        self.protocol('WM_DELETE_WINDOW', self.close)
        main = ttk.Frame(self)
        main.pack(fill='both', expand=True, padx=sc(12), pady=sc(8))
        self.curlbl = ttk.Label(main, font=('Segoe UI', 12, 'bold'))
        self.curlbl.pack(anchor='w', pady=(0, sc(6)))
        top = ttk.Frame(main)
        top.pack(fill='x')
        kb = ttk.LabelFrame(top, text=' KB & Rel Mouse ')
        kb.pack(side='left', fill='y')
        for row in KEYROWS:
            r = ttk.Frame(kb)
            r.pack(anchor='w', padx=4, pady=1)
            for k in row:
                self.kbtn(r, k).pack(side='left', padx=1)
        side = ttk.LabelFrame(top, text=' Keyboard & Mouse ')
        side.pack(side='left', padx=sc(8), fill='y')
        self._side(side)
        ex = ttk.LabelFrame(top, text=' Extra ')
        ex.pack(side='left', fill='y')
        self._extra(ex)
        bot = ttk.Frame(main)
        bot.pack(fill='both', expand=True, pady=sc(10))
        left = ttk.Frame(bot)
        left.pack(side='left', fill='y', padx=(0, sc(14)))
        ttk.Radiobutton(left, text='Regular', value='Regular', variable=self.layer, command=self.update_cur).pack(anchor='w')
        ttk.Radiobutton(left, text='Shift Modifier', value='Shift', variable=self.layer, command=self.update_cur).pack(anchor='w')
        ttk.Button(left, text='Default', style='Accent.TButton', command=lambda: self.assign('Default')).pack(fill='x', pady=(sc(14), 4))
        ttk.Button(left, text='Unbound', command=lambda: self.assign('Unbound')).pack(fill='x', pady=4)
        ttk.Button(left, text='Use this button as Shift', command=self.make_shift).pack(fill='x', pady=4)
        ttk.Button(left, text='Close', command=self.close).pack(fill='x', pady=(sc(14), 0))
        mid = ttk.Frame(bot)
        mid.pack(side='left')
        ttk.Label(mid, text='Or click a controller button here to make %s act as it:' % label).pack(anchor='w')
        self.pic = Pic(mid, app, sc(580), on_click=self.pick)
        self.pic.pack(pady=sc(6))
        self.pic.load(app.look_kind())
        self.update_cur()

    def kbtn(self, parent, key):
        if key == '':
            return ttk.Label(parent, width=4)
        return ttk.Button(parent, text=DISP.get(key, key), width=KEYW.get(key, 4), style='Key.TButton',
                          command=lambda k=key: self.key(k))

    def _side(self, f):
        g = ttk.Frame(f)
        g.grid(row=0, column=0, padx=6, pady=4, sticky='n')
        for r, row in enumerate([['Prt', 'Scl', 'Brk'], ['Ins', 'Home', 'PgUp'], ['Del', 'End', 'PgDn'],
                                 ['', 'Up', ''], ['Left', 'Down', 'Right']]):
            for c, k in enumerate(row):
                if k:
                    self.kbtn(g, k).grid(row=r, column=c, padx=1, pady=1)
        n = ttk.Frame(f)
        n.grid(row=0, column=1, padx=6, pady=4, sticky='n')
        for r, row in enumerate([['NumLock', 'Num/', 'Num*', 'Num-'], ['Num7', 'Num8', 'Num9', 'Num+'],
                                 ['Num4', 'Num5', 'Num6', ''], ['Num1', 'Num2', 'Num3', 'NumEnter'],
                                 ['Num0', '', 'Num.', '']]):
            for c, k in enumerate(row):
                if k:
                    self.kbtn(n, k).grid(row=r, column=c, padx=1, pady=1)
        m = ttk.Frame(f)
        m.grid(row=1, column=0, columnspan=2, pady=4)
        for k in ('Prev', 'Play/Pause', 'Stop', 'Next', 'Vol-', 'Vol+', 'Mute'):
            self.kbtn(m, k).pack(side='left', padx=1)
        ms = ttk.Frame(f)
        ms.grid(row=2, column=0, columnspan=2, pady=2)
        for k in ('Mouse Left', 'Mouse Middle', 'Mouse Right', 'Mouse X1', 'Mouse X2', 'Wheel Up', 'Wheel Down'):
            self.kbtn(ms, k).pack(side='left', padx=1)
        mv = ttk.Frame(f)
        mv.grid(row=3, column=0, columnspan=2, pady=2)
        for k in ('Mouse Move Up', 'Mouse Move Down', 'Mouse Move Left', 'Mouse Move Right'):
            self.kbtn(mv, k).pack(side='left', padx=1)

    def _extra(self, f):
        ttk.Checkbutton(f, text='Toggle (press once = on, again = off)', variable=self.tog).pack(anchor='w', padx=8, pady=(8, 2))
        ttk.Checkbutton(f, text='Scan Code (for games that ignore normal keys)', variable=self.scan).pack(anchor='w', padx=8, pady=2)
        ttk.Label(f, text='Rumble test', font=('Segoe UI', 10, 'bold')).pack(anchor='w', padx=8, pady=(12, 0))
        Slider(f, 'Heavy', self.rum, 'heavy', 0, 100, 1).pack(fill='x', padx=8, pady=2)
        Slider(f, 'Light', self.rum, 'light', 0, 100, 1).pack(fill='x', padx=8, pady=2)
        ttk.Button(f, text='Test rumble', command=lambda: self.app.engine.test_rumble(
            0, self.rum['heavy'] / 100.0, self.rum['light'] / 100.0)).pack(anchor='w', padx=8, pady=4)
        ttk.Button(f, text='Record A Macro', command=self.open_macro).pack(fill='x', padx=8, pady=(12, 8))

    # ---- actions
    def target_map(self):
        if self.layer.get() == 'Regular':
            return self.app.prof['map']
        return self.app.prof.setdefault('smap', {})

    def update_cur(self):
        v = self.target_map().get(self.src, 'Default')
        self.curlbl.configure(text='%s layer:  %s  ->  %s' % (self.layer.get(), self.label, map_label(v)))

    def assign(self, val):
        m = self.target_map()
        if val == 'Default':
            m.pop(self.src, None)
        else:
            m[self.src] = val
        self.app.fill_tree()
        self.update_cur()

    def key(self, name):
        self.assign({'k': name, 'scan': int(self.scan.get()), 'toggle': int(self.tog.get())})

    def pick(self, src, name):
        if src in E.OUT_NAMES:
            self.assign(src)

    def make_shift(self):
        self.app.prof['map'][self.src] = 'Shift'
        self.app.fill_tree()
        self.update_cur()

    def open_macro(self):
        idx = next((i for i, a in enumerate(self.app.prof['actions'])
                    if a.get('type') == 'Macro' and a.get('src') == self.src), None)
        self.app.open_macro(self.src, self.label, idx)

    def close(self):
        self.app.rec = None
        self.app.dlg = None
        self.destroy()


MODE_LBL = {'Once': 'Play Once', 'Repeat while held': 'Repeat While Held', 'Toggle repeat': 'Toggle Repeat'}
MODE_VAL = {v: k for k, v in MODE_LBL.items()}
KEYSYM = {'space': 'Space', 'Return': 'Enter', 'KP_Enter': 'NumEnter', 'BackSpace': 'BkSpace', 'Tab': 'Tab',
          'Escape': 'Esc', 'Shift_L': 'LShift', 'Shift_R': 'RShift', 'Control_L': 'LCtrl', 'Control_R': 'RCtrl',
          'Alt_L': 'LAlt', 'Alt_R': 'RAlt', 'Caps_Lock': 'Caps', 'Left': 'Left', 'Right': 'Right', 'Up': 'Up',
          'Down': 'Down', 'Insert': 'Ins', 'Delete': 'Del', 'Home': 'Home', 'End': 'End', 'Prior': 'PgUp',
          'Next': 'PgDn', 'grave': '`', 'minus': '-', 'equal': '=', 'bracketleft': '[', 'bracketright': ']',
          'backslash': '\\', 'semicolon': ';', 'apostrophe': "'", 'comma': ',', 'period': '.', 'slash': '/',
          'Win_L': 'LWin', 'Win_R': 'RWin', 'Super_L': 'LWin', 'Super_R': 'RWin'}
for _i in range(1, 13):
    KEYSYM['F%d' % _i] = 'F%d' % _i


def ev_text(ev):
    kind, v = ev
    if kind == 'wait':
        return 'Wait %d ms' % v
    nm = ('Key ' + v.split(':', 1)[1]) if v.startswith(('K:', 'KS:')) else (v.split(':', 1)[1] if v.startswith('M:') else v)
    return '%s %s' % (nm, 'Down' if kind == 'down' else 'Up')


def load_presets():
    try:
        return json.load(open(PRESET_FILE))
    except Exception:
        return {}


class MacroEditor(tk.Toplevel):
    """DS4Windows-style macro editor: Macro Order list, Record, Insert Wait, presets, play mode."""

    def __init__(self, app, src, label, idx=None):
        super().__init__(app)
        self.app, self.src, self.label, self.idx = app, src, label, idx
        sc = app.sc
        self.title('Select action for %s' % label)
        self.configure(bg=app.theme()['bg'])
        self.geometry('%dx%d' % (min(sc(1180), self.winfo_screenwidth() - 40), min(sc(720), self.winfo_screenheight() - 80)))
        self.transient(app)
        self.protocol('WM_DELETE_WINDOW', self.close)
        act = app.prof['actions'][idx] if idx is not None and idx < len(app.prof['actions']) else None
        self.events = [list(e) for e in (act.get('events') or E.steps_to_events(act.get('steps', [])))] if act else []
        self.recording, self.last, self.prev, self.held_keys = False, None, set(), set()
        self.mode = tk.StringVar(value=MODE_LBL.get(act.get('mode') if act else 'Once', 'Play Once'))
        self.delays = tk.IntVar(value=1)
        self.name = tk.StringVar(value=act.get('name') if act else 'macro ' + src)
        main = ttk.Frame(self)
        main.pack(fill='both', expand=True, padx=sc(8), pady=sc(6))
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)
        head = ttk.Frame(main)
        head.grid(row=0, column=0, sticky='ew')
        ttk.Label(head, text='Macro Order').pack(side='left')
        ttk.Label(head, text='Use Keyboard/Mouse + Controller 1 to record').pack(side='right')
        self.lb = tk.Listbox(main, font=('Segoe UI', 11), activestyle='none', exportselection=False)
        self.lb.grid(row=1, column=0, sticky='nsew', pady=(sc(4), 0))
        app.canv.append(self.lb)
        self.lb.bind('<Double-1>', self.edit_wait)
        self.lb.bind('<Delete>', self.del_selected)
        for btn, nm in ((1, 'Mouse Left'), (2, 'Mouse Middle'), (3, 'Mouse Right')):
            self.lb.bind('<ButtonPress-%d>' % btn, lambda e, n=nm: self.mouse(n, True))
            self.lb.bind('<ButtonRelease-%d>' % btn, lambda e, n=nm: self.mouse(n, False))
        self.bind('<KeyPress>', lambda e: self.on_key(e, True))
        self.bind('<KeyRelease>', lambda e: self.on_key(e, False))
        side = ttk.Frame(main)
        side.grid(row=0, column=1, rowspan=2, sticky='n', padx=(sc(10), 0))
        r = ttk.Frame(side)
        r.pack(fill='x', pady=2)
        ttk.Button(r, text='Save', command=self.save).pack(side='left', expand=True, fill='x', padx=(0, 3))
        ttk.Button(r, text='Cancel', command=self.close).pack(side='left', expand=True, fill='x')
        self.recb = ttk.Button(side, text='Record', style='Accent.TButton', command=self.toggle_rec)
        self.recb.pack(fill='x', pady=sc(8))
        ttk.Button(side, text='Clear', command=self.clear).pack(anchor='e', pady=2)
        r = ttk.Frame(side)
        r.pack(fill='x', pady=sc(8))
        ttk.Button(r, text='Load Preset', command=self.load_preset).pack(side='left', expand=True, fill='x', padx=(0, 3))
        ttk.Button(r, text='Save Preset', command=self.save_preset).pack(side='left', expand=True, fill='x')
        ttk.Button(side, text='Insert Press...', command=self.insert_press).pack(fill='x', pady=2)
        ttk.Button(side, text='Insert Wait', command=self.insert_wait).pack(fill='x', pady=2)
        ttk.Checkbutton(side, text='Record Delays', variable=self.delays).pack(pady=sc(8))
        ttk.Label(side, text='Double click on a wait to edit the time', wraplength=sc(250)).pack(anchor='w', pady=(0, sc(6)))
        ttk.Combobox(side, textvariable=self.mode, values=list(MODE_VAL), state='readonly').pack(fill='x')
        ttk.Label(side, text='Name').pack(anchor='w', pady=(sc(14), 0))
        ttk.Entry(side, textvariable=self.name).pack(fill='x')
        ttk.Label(side, text='Trigger button: %s' % src).pack(anchor='w', pady=(sc(10), 0))
        ttk.Label(side, wraplength=sc(250), text='Tip: keys you press while this window is active, and mouse '
                  'clicks inside the list, are recorded too.').pack(anchor='w', pady=sc(8))
        self.refresh()

    def refresh(self, select=None):
        self.lb.delete(0, 'end')
        for e in self.events:
            self.lb.insert('end', ev_text(e))
        if select is not None and self.events:
            select = max(0, min(select, len(self.events) - 1))
            self.lb.selection_set(select)
            self.lb.see(select)

    # ---- recording
    def _add(self, kind, val):
        now = time.time()
        if self.delays.get() and self.last is not None:
            gap = int((now - self.last) * 1000)
            if gap >= 10:
                self.events.append(['wait', gap])
        self.last = now
        self.events.append([kind, val])
        self.refresh(len(self.events) - 1)

    def feed(self, pressed):
        if not self.recording:
            return
        for b in sorted(pressed - self.prev):
            self._add('down', b)
        for b in sorted(self.prev - pressed):
            self._add('up', b)
        self.prev = set(pressed)

    def on_key(self, e, down):
        if not self.recording:
            return None
        name = KEYSYM.get(e.keysym) or (e.keysym.upper() if len(e.keysym) == 1 and e.keysym.isalnum() else None)
        if not name:
            return None
        k = 'K:' + name
        if down:
            if k in self.held_keys:
                return 'break'
            self.held_keys.add(k)
            self._add('down', k)
        elif k in self.held_keys:
            self.held_keys.discard(k)
            self._add('up', k)
        return 'break'

    def mouse(self, name, down):
        if not self.recording:
            return None
        k = 'M:' + name
        if down:
            self.held_keys.add(k)
            self._add('down', k)
        elif k in self.held_keys:
            self.held_keys.discard(k)
            self._add('up', k)
        return 'break'

    def toggle_rec(self):
        if not self.recording:
            self.recording, self.last, self.prev, self.held_keys = True, None, set(), set()
            self.recb.configure(text='Stop')
            self.focus_force()
            self.app.say('Recording... press buttons on controller 1 (or keys), then click Stop.')
        else:
            self.stop_rec()

    def stop_rec(self):
        if self.recording:
            for b in sorted(self.prev):
                self._add('up', b)
            for k in sorted(self.held_keys):
                self._add('up', k)
            self.recording, self.prev, self.held_keys = False, set(), set()
            self.recb.configure(text='Record')

    # ---- editing
    def clear(self):
        self.events.clear()
        self.refresh()

    def insert_wait(self):
        sel = self.lb.curselection()
        at = sel[0] + 1 if sel else len(self.events)
        self.events.insert(at, ['wait', 100])
        self.refresh(at)

    def insert_press(self):
        s = simpledialog.askstring('Insert Press', 'What to press (join several with +). Examples:\n'
                                   'A   RT   D-pad Up   LS Up   RS Right   Key:Space   Scan:W   Mouse Left', parent=self)
        if not s:
            return
        names = [E.parse_macro_name(x) for x in s.split('+')]
        if None in names:
            self.app.say('Unknown name in "%s". Examples: A, RT, LS Up, Key:Space, Scan:W, Mouse Left' % s)
            return
        ms = simpledialog.askinteger('Insert Press', 'How long to hold it (milliseconds):', initialvalue=50,
                                     minvalue=5, maxvalue=600000, parent=self)
        if not ms:
            return
        sel = self.lb.curselection()
        at = sel[0] + 1 if sel else len(self.events)
        new = [['down', n] for n in names] + [['wait', ms]] + [['up', n] for n in names]
        self.events[at:at] = new
        self.refresh(at + len(new) - 1)

    def edit_wait(self, e=None):
        sel = self.lb.curselection()
        if not sel or self.events[sel[0]][0] != 'wait':
            return
        v = simpledialog.askinteger('Edit wait', 'Wait time in milliseconds:', initialvalue=self.events[sel[0]][1],
                                    minvalue=1, maxvalue=600000, parent=self)
        if v:
            self.events[sel[0]][1] = v
            self.refresh(sel[0])

    def del_selected(self, e=None):
        sel = self.lb.curselection()
        if sel and not self.recording:
            self.events.pop(sel[0])
            self.refresh(sel[0])

    def save_preset(self):
        n = simpledialog.askstring('Save Preset', 'Preset name:', parent=self)
        if n and self.events:
            p = load_presets()
            p[n.strip()] = [list(x) for x in self.events]
            json.dump(p, open(PRESET_FILE, 'w'), indent=1)
            self.app.say('Preset "%s" saved.' % n.strip())

    def load_preset(self):
        p = load_presets()
        if not p:
            self.app.say('No presets saved yet. Use Save Preset first.')
            return
        w = tk.Toplevel(self)
        w.title('Load Preset')
        w.configure(bg=self.app.theme()['bg'])
        w.transient(self)
        lb = tk.Listbox(w, height=10, width=34, exportselection=False)
        lb.pack(padx=10, pady=10)
        self.app.canv.append(lb)
        names = sorted(p)
        for n in names:
            lb.insert('end', n)

        def do_load():
            sel = lb.curselection()
            if sel:
                self.events = [list(x) for x in p[names[sel[0]]]]
                self.refresh(0)
                w.destroy()

        def do_del():
            sel = lb.curselection()
            if sel:
                p.pop(names[sel[0]], None)
                json.dump(p, open(PRESET_FILE, 'w'), indent=1)
                w.destroy()
        r = ttk.Frame(w)
        r.pack(pady=(0, 10))
        ttk.Button(r, text='Load', style='Accent.TButton', command=do_load).pack(side='left', padx=4)
        ttk.Button(r, text='Delete', command=do_del).pack(side='left', padx=4)
        ttk.Button(r, text='Close', command=w.destroy).pack(side='left', padx=4)

    def save(self):
        self.stop_rec()
        steps = E.events_to_steps(self.events)
        if not steps:
            self.app.say('The macro is empty - record something or use Insert Wait first.')
            return
        act = {'type': 'Macro', 'name': self.name.get().strip() or 'macro ' + self.src, 'src': self.src,
               'mode': MODE_VAL[self.mode.get()], 'steps': steps, 'events': [list(e) for e in self.events]}
        acts = self.app.prof['actions']
        if self.idx is not None and self.idx < len(acts):
            acts[self.idx] = act
        else:
            acts.append(act)
        self.app.say('Macro saved on %s (%s). Press Save on the Profiles tab to keep it.' % (self.src, self.mode.get()))
        self.close()
        self.app.build_profile_panels()

    def close(self):
        self.stop_rec()
        self.app.macroed = None
        try:
            self.destroy()
        except tk.TclError:
            pass


class Overlay(tk.Toplevel):
    """Always-on-top input display: what YOU press (white ring) vs what Prada SENDS to the game (filled)."""
    ROWS = [['A', 'B', 'X', 'Y'], ['LB', 'RB', 'LS click', 'RS click'], ['View', 'Menu', 'Guide', 'D-pad Up'],
            ['D-pad Left', 'D-pad Down', 'D-pad Right']]
    SHORT = {'LS click': 'L3', 'RS click': 'R3', 'D-pad Up': 'Up', 'D-pad Down': 'Dn', 'D-pad Left': 'Lt',
             'D-pad Right': 'Rt', 'Guide': 'Xbox'}

    def __init__(self, app):
        super().__init__(app)
        self.app, self.sc = app, app.sc
        sc = self.sc
        self.overrideredirect(True)
        self.attributes('-topmost', True)
        try:
            self.attributes('-alpha', 0.92)
        except tk.TclError:
            pass
        self.W, self.H = sc(480), sc(290)
        self.geometry('%dx%d+%d+%d' % (self.W, self.H, sc(30), sc(30)))
        self.cv = tk.Canvas(self, width=self.W, height=self.H, highlightthickness=1, bg='#14171c',
                            highlightbackground='#555555')
        self.cv.pack()
        self.dx = self.dy = 0
        self.cv.bind('<ButtonPress-1>', self._down)
        self.cv.bind('<B1-Motion>', self._move)
        self.cv.bind('<Button-3>', lambda e: app.toggle_overlay())

    def _down(self, e):
        self.dx, self.dy = e.x, e.y

    def _move(self, e):
        self.geometry('+%d+%d' % (self.winfo_x() + e.x - self.dx, self.winfo_y() + e.y - self.dy))

    def refresh(self, snap, warn):
        cv, sc = self.cv, self.sc
        acc = self.app.theme()['ac']
        cv.delete('all')
        f = ('Segoe UI', 8)
        cv.create_text(sc(8), sc(10), anchor='w', text='Prada overlay  -  drag to move, right-click to close', fill='#8a8f98', font=f)
        p = next((q for q in snap['pads'] if q['slot'] == 0), None)
        if not p or 'sent' not in p:
            cv.create_text(self.W // 2, self.H // 2, text='No controller detected', fill='#ff5a5a', font=('Segoe UI', 12, 'bold'))
            return
        real, sent, r = set(p['pressed']), p['sent'], p['raw']
        st = sent['sticks']
        for cx, rx, ry, sx, sy, nm in ((sc(70), r[0], r[1], st[0], st[1], 'Left stick'), (sc(185), r[2], r[3], st[2], st[3], 'Right stick')):
            cy, R = sc(105), sc(36)
            cv.create_oval(cx - R, cy - R, cx + R, cy + R, outline='#666666', width=2)
            cv.create_oval(cx + rx * R - sc(6), cy + ry * R - sc(6), cx + rx * R + sc(6), cy + ry * R + sc(6), outline='#ffffff', width=2)
            cv.create_oval(cx + sx * R - sc(4), cy + sy * R - sc(4), cx + sx * R + sc(4), cy + sy * R + sc(4), fill=acc, outline='')
            cv.create_text(cx, cy + R + sc(12), text=nm, fill='#aaaaaa', font=f)
        for x, nm, rv, sv in ((sc(255), 'LT', r[4], sent['lt']), (sc(292), 'RT', r[5], sent['rt'])):
            top, bot = sc(70), sc(140)
            cv.create_rectangle(x, top, x + sc(26), bot, outline='#666666')
            cv.create_rectangle(x, bot - (bot - top) * sv, x + sc(26), bot, fill=acc, outline='')
            cv.create_rectangle(x, bot - (bot - top) * rv, x + sc(26), bot, outline='#ffffff', width=2)
            cv.create_text(x + sc(13), bot + sc(11), text=nm, fill='#aaaaaa', font=f)
        for ri, row in enumerate(self.ROWS):
            for ci, nm in enumerate(row):
                x0, y0 = sc(340) + ci * sc(34), sc(36) + ri * sc(30)
                on = nm in sent['btn']
                cv.create_rectangle(x0, y0, x0 + sc(31), y0 + sc(26), fill=acc if on else '#1d2025',
                                    outline='#ffffff' if nm in real else '#555555', width=2 if nm in real else 1)
                cv.create_text(x0 + sc(15), y0 + sc(13), text=self.SHORT.get(nm, nm), fill='#000000' if on else '#cccccc', font=f)
        y = sc(178)
        mac = sent['macros']
        cv.create_text(sc(8), y, anchor='w', text='Macro running: ' + (', '.join(mac) if mac else '-'),
                       fill=acc if mac else '#8a8f98', font=('Segoe UI', 10, 'bold'))
        cv.create_text(sc(8), y + sc(20), anchor='w', fill='#cccccc', font=f,
                       text='Keys / mouse sent: ' + (', '.join(k.split(':', 1)[1] for k in sent['keys']) or '-'))
        cv.create_text(sc(8), y + sc(36), anchor='w', fill='#cccccc', font=f,
                       text='Connection: %s    Output to games: %s' % (p.get('conn', '?'), 'ON' if p['out'] else 'OFF'))
        cv.create_text(sc(8), y + sc(52), anchor='w', fill='#8a8f98', font=f,
                       text='White ring = you pressed it.  Filled = Prada sent it to the game.')
        if warn:
            cv.create_text(sc(8), self.H - sc(30), anchor='w', fill='#ff5a5a', font=('Segoe UI', 9, 'bold'), width=self.W - sc(16), text=warn)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Prada DS4Windows %s' % VERSION)
        try:
            self.ui = max(1.0, self.winfo_fpixels('1i') / 96.0)
        except Exception:
            self.ui = 1.0
        for nm in ('TkDefaultFont', 'TkTextFont', 'TkMenuFont', 'TkHeadingFont', 'TkFixedFont'):
            try:
                tkfont.nametofont(nm).configure(family='Segoe UI' if nm != 'TkFixedFont' else 'Consolas', size=10)
            except tk.TclError:
                pass
        self.geometry('%dx%d' % (min(self.sc(1400), self.winfo_screenwidth() - 60),
                                 min(self.sc(880), self.winfo_screenheight() - 90)))
        self.pics, self.dlg, self._tsig, self.macroed = [], None, None, None
        self.nopad_since, self.hh_fix, self.banner_on = None, 0.0, False
        self.overlay, self.hh_state, self.hh_poll = None, None, 0.0
        self.mlist = None
        self.canv, self.graphs, self.cards, self.sig, self.note, self.rec = [], [], [], None, None, None
        self.logq = queue.Queue()
        self.cfg = {'theme': 'Green & black', 'poll': 250, 'true_black': False, 'sdl_xbox': False, 'auto_cloak': True, 'rawmap': {},
                    'flip_ds4_y': False, 'slots': {}, 'auto': []}
        self.profiles = {'default': E.new_profile()}
        self._load()
        self.cur = 'default' if 'default' in self.profiles else next(iter(self.profiles))
        for i in range(4):
            self.slot(i)
        self.engine = E.Engine(self.provider, self.log, self.cfg['sdl_xbox'])
        self.engine.hz = self.cfg['poll']
        self.engine.rawmap = self.cfg['rawmap']
        self.engine.flip_ds4_y = self.cfg['flip_ds4_y']
        self.engine.start()
        self.style = ttk.Style(self)
        self.style.theme_use('clam')
        self._build()
        self.apply_theme()
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.after(50, self.tick)
        self.after(900, self.welcome)
        self.after(3000, self.auto_check)

    # ---- persistence
    def _load(self):
        try:
            self.cfg.update(json.load(open(CFG_FILE)))
        except Exception:
            pass
        try:
            self.profiles = json.load(open(PRF_FILE))
        except Exception:
            pass
        for p in self.profiles.values():
            E.fix_profile(p)
        if not self.profiles:
            self.profiles = {'default': E.new_profile()}

    def save(self):
        json.dump(self.cfg, open(CFG_FILE, 'w'), indent=1)
        json.dump(self.profiles, open(PRF_FILE, 'w'), indent=1)

    def say(self, text):
        self.note = (text, time.time() + 5)

    def sc(self, v):
        return int(v * self.ui)

    def log(self, msg):
        self.logq.put('%s  %s' % (time.strftime('%H:%M:%S'), msg))

    def theme(self):
        t = dict(THEMES.get(self.cfg['theme'], THEMES['Green & black']))
        if self.cfg['true_black'] and not self.cfg['theme'].startswith(('Solid', 'NVIDIA', 'Damascus', 'Gold', 'Forest')):
            t['bg'] = t['pn'] = '#000000'
        return t

    def slot(self, i):
        return self.cfg['slots'].setdefault(str(i), {'profile': 'default', 'out': 'x360', 'look': None, 'active': False})

    def provider(self, slot):
        sc = self.slot(slot)
        prof = self.profiles.get(sc.get('profile'), self.profiles.get('default') or next(iter(self.profiles.values())))
        return prof, (sc.get('out', 'x360') if sc.get('active') else None)

    @property
    def prof(self):
        return self.profiles[self.cur]

    # ---- layout
    def _build(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill='both', expand=True, padx=6, pady=6)
        names = ['Controllers', 'Profiles', 'Macros', 'Input Test', 'Controller Look', 'Auto Profiles', 'Settings', 'Log']
        self.tabs = {}
        for n in names:
            f = ttk.Frame(self.nb)
            self.nb.add(f, text=n)
            self.tabs[n] = f
        self._build_controllers()
        self._build_profiles()
        self._build_macros()
        self._build_test()
        self._build_look()
        self._build_auto()
        self._build_settings()
        self.logbox = tk.Text(self.tabs['Log'], state='disabled', font=('Consolas', 9), wrap='word')
        self.logbox.pack(fill='both', expand=True)
        self.canv.append(self.logbox)
        self.status = ttk.Label(self, text='Starting...')
        self.status.pack(fill='x', padx=8, pady=(0, 4))

    def _build_controllers(self):
        t = self.tabs['Controllers']
        top = ttk.Frame(t)
        top.pack(fill='x', padx=8, pady=6)
        ttk.Button(top, text='Check my setup', style='Accent.TButton', command=self.health).pack(side='right')
        ttk.Button(top, text='Overlay (show / hide)', command=self.toggle_overlay).pack(side='right', padx=6)
        ttk.Label(top, text='Plug in a controller or press any button. Click "Start output" so games see your '
                            'changed controller.', wraplength=self.sc(1000)).pack(side='left')
        self.banner = tk.Label(t, text='', fg='#ff5a5a', bg=self.theme()['bg'], anchor='w', justify='left',
                               font=('Segoe UI', 10, 'bold'), wraplength=self.sc(1100))
        self.cardhost = ttk.Frame(t)
        self.cardhost.pack(fill='both', expand=True, padx=8)

    def rebuild_cards(self, pads):
        for c in self.cards:
            c['frame'].destroy()
        self.cards = []
        show = pads or [None]
        for n, p in enumerate(show):
            slot = p['slot'] if p else 0
            sc = self.slot(slot)
            kind = (sc.get('look') or (p['kind'] if p else 'series'))
            f = ttk.LabelFrame(self.cardhost, text=(' Controller %d: %s ' % (slot + 1, KINDS.get(kind, kind))) if p
                               else ' No controller found ')
            f.grid(row=n // 2, column=n % 2, padx=6, pady=6, sticky='n')
            pic = Pic(f, self, self.sc(430))
            self.canv.append(pic)
            pic.load(kind)
            pic.pack(padx=6, pady=6)
            st = ttk.Label(f, text=(p['name'] if p else 'Waiting for a controller...'), wraplength=420)
            st.pack(anchor='w', padx=6)
            live = ttk.Label(f, text='')
            live.pack(anchor='w', padx=6)
            row = ttk.Frame(f)
            row.pack(fill='x', padx=6, pady=6)
            ttk.Label(row, text='Profile').pack(side='left')
            pv = tk.StringVar(value=sc['profile'])
            pc = ttk.Combobox(row, textvariable=pv, values=list(self.profiles), state='readonly', width=14)
            pc.pack(side='left', padx=4)
            pc.bind('<<ComboboxSelected>>', lambda e, s=sc, v=pv: (s.__setitem__('profile', v.get()), self.save()))
            ttk.Label(row, text='Output').pack(side='left', padx=(8, 0))
            ov = tk.StringVar(value=OUT_LABEL[sc['out']])
            oc = ttk.Combobox(row, textvariable=ov, values=list(OUT_LABEL.values()), state='readonly', width=11)
            oc.pack(side='left', padx=4)
            oc.bind('<<ComboboxSelected>>', lambda e, s=sc, v=ov: (s.__setitem__('out', LABEL_OUT[v.get()]), self.save()))
            btn = ttk.Button(row, style='Accent.TButton')
            btn.pack(side='right')
            card = {'frame': f, 'pic': pic, 'live': live, 'btn': btn, 'slot': slot, 'has': bool(p)}

            def toggle(s=sc, b=btn):
                s['active'] = not s['active']
                self._btn_text(b, s)
                self.save()
                self.apply_cloak()
            btn.configure(command=toggle)
            self._btn_text(btn, sc)
            self.cards.append(card)
        self.apply_theme()

    @staticmethod
    def _btn_text(btn, sc):
        btn.configure(text='Stop output' if sc['active'] else 'Start output')

    def _build_profiles(self):
        t = self.tabs['Profiles']
        top = ttk.Frame(t)
        top.pack(fill='x', padx=8, pady=6)
        ttk.Label(top, text='Profile').pack(side='left')
        self.pv = tk.StringVar(value=self.cur)
        self.pcombo = ttk.Combobox(top, textvariable=self.pv, values=list(self.profiles), state='readonly', width=16)
        self.pcombo.pack(side='left', padx=4)
        self.pcombo.bind('<<ComboboxSelected>>', lambda e: self.select_profile(self.pv.get()))
        self.nv = tk.StringVar(value=self.cur)
        ttk.Entry(top, textvariable=self.nv, width=16).pack(side='left', padx=4)
        ttk.Button(top, text='Save', style='Accent.TButton', command=self.save_profile).pack(side='left', padx=2)
        ttk.Button(top, text='New', command=self.new_profile).pack(side='left', padx=2)
        ttk.Button(top, text='Delete', command=self.del_profile).pack(side='left', padx=2)
        ttk.Button(top, text='Export...', command=self.export_profile).pack(side='left', padx=2)
        ttk.Button(top, text='Import...', command=self.import_profile).pack(side='left', padx=2)
        self.presetv = tk.StringVar(value='Select Preset')
        pc = ttk.Combobox(top, textvariable=self.presetv, values=list(PRESETS), state='readonly', width=24)
        pc.pack(side='left', padx=8)
        pc.bind('<<ComboboxSelected>>', lambda e: self.apply_preset())
        ttk.Label(top, text='Use for controller').pack(side='left', padx=(12, 2))
        self.slotv = tk.StringVar(value='1')
        ttk.Combobox(top, textvariable=self.slotv, values=['1', '2', '3', '4'], state='readonly', width=3).pack(side='left')
        ttk.Button(top, text='Use this profile', command=self.use_profile).pack(side='left', padx=4)
        body = ttk.Frame(t)
        body.pack(fill='both', expand=True, padx=8)
        left = ttk.Frame(body)
        left.pack(side='left', fill='y')
        self.ppic = Pic(left, self, self.sc(520), on_click=self.pic_click)
        self.canv.append(self.ppic)
        self.ppic.load('series')
        self.ppic.pack()
        ttk.Label(left, text='Click a button on the photo (or a row) to remap it.').pack(anchor='w', pady=4)
        self.tree = ttk.Treeview(left, columns=('src', 'dst', 'sh'), show='headings', height=12)
        self.tree.heading('src', text='Button')
        self.tree.heading('dst', text='Sends')
        self.tree.heading('sh', text='Shift layer')
        self.tree.column('src', width=self.sc(100))
        self.tree.column('dst', width=self.sc(150))
        self.tree.column('sh', width=self.sc(110))
        self.tree.bind('<Double-1>', lambda e: self.open_dialog())
        self.tree.pack(fill='x')
        self.tree.bind('<<TreeviewSelect>>', self.tree_select)
        rb = ttk.Frame(left)
        rb.pack(fill='x', pady=4)
        self.tv = tk.StringVar(value='Default')
        self.tcombo = ttk.Combobox(rb, textvariable=self.tv, values=E.TARGETS + ['Shift'], state='readonly', width=16)
        self.tcombo.pack(side='left')
        self.tcombo.bind('<<ComboboxSelected>>', self.set_map)
        right = ttk.Notebook(body)
        right.pack(side='left', fill='both', expand=True, padx=(8, 0))
        self.pn = {}
        for n in ('Axis Config', 'Special Actions', 'Lightbar', 'Other'):
            f = ttk.Frame(right)
            right.add(f, text=n)
            self.pn[n] = f
        self.axis = Scroll(self.pn['Axis Config'], self)
        self.axis.pack(fill='both', expand=True)
        self.build_profile_panels()

    def build_profile_panels(self):
        for w in self.axis.inner.winfo_children():
            w.destroy()
        for n in ('Special Actions', 'Lightbar', 'Other'):
            for w in self.pn[n].winfo_children():
                w.destroy()
        self.graphs = []
        for title, key, sch, trig in (('LS (left stick)', 'ls', STICK, 0), ('RS (right stick)', 'rs', STICK, 0),
                                      ('L2 (left trigger)', 'l2', TRIG, 1), ('R2 (right trigger)', 'r2', TRIG, 1)):
            lf = ttk.LabelFrame(self.axis.inner, text=' %s ' % title)
            lf.pack(fill='x', padx=6, pady=6)
            cv = tk.Canvas(lf, width=self.sc(380), height=self.sc(120), highlightthickness=1)
            cv.pack(pady=4)
            self.canv.append(cv)
            self.graphs.append((cv, key))
            self.fields(lf, self.prof[key], sch)
        self.build_actions()
        self.build_light()
        f = self.pn['Other']
        ttk.Label(f, text='Rumble from games is passed to your real controller.').pack(anchor='w', padx=8, pady=6)
        Slider(f, 'Rumble Strength', self.prof['ot'], 'rumble', 0, 100, .1).pack(fill='x', padx=8, pady=4)
        Slider(f, 'Mouse Speed (px/sec)', self.prof['ot'], 'mouse', 100, 6000, 10).pack(fill='x', padx=8, pady=4)
        Slider(f, 'Min macro press (ms)', self.prof['ot'], 'min_hold', 5, 200, 1).pack(fill='x', padx=8, pady=4)
        ttk.Label(f, wraplength=self.sc(520), text='Every macro press lasts at least this long so games running at low FPS still see it. '
                  'Lower it only if a macro needs very quick taps.').pack(anchor='w', padx=8)
        ttk.Label(f, text='Gyro, touchpad and real lightbar LEDs are not in this version.').pack(anchor='w', padx=8, pady=6)
        self.fill_tree()
        if self.mlist is not None:
            self.refresh_macros()
        self.apply_theme()

    def fields(self, parent, store, sch):
        for fd in sch:
            key, label, typ = fd[0], fd[1], fd[2]
            if typ == 'r':
                Slider(parent, label, store, key, fd[3], fd[4], fd[5]).pack(fill='x', padx=8, pady=1)
            elif typ == 's':
                r = ttk.Frame(parent)
                r.pack(fill='x', padx=8, pady=1)
                ttk.Label(r, text=label, width=24).pack(side='left')
                v = tk.StringVar(value=store[key])
                c = ttk.Combobox(r, textvariable=v, values=fd[3], state='readonly', width=22)
                c.pack(side='left')
                c.bind('<<ComboboxSelected>>', lambda e, s=store, k=key, v=v: s.__setitem__(k, v.get()))
            else:
                v = tk.IntVar(value=store[key])
                ttk.Checkbutton(parent, text=label, variable=v,
                                command=lambda s=store, k=key, v=v: s.__setitem__(k, int(v.get()))).pack(anchor='w', padx=8)

    def build_actions(self):
        f = self.pn['Special Actions']
        P = self.prof
        ttk.Label(f, text='Your actions (Turbo and Macros):').pack(anchor='w', padx=8, pady=(6, 0))
        lb = tk.Listbox(f, height=5)
        lb.pack(fill='x', padx=8, pady=4)
        self.canv.append(lb)

        def desc(a):
            if a.get('type') == 'Turbo':
                return 'Turbo: hold %s -> %s @ %s/s' % (a['src'], a['target'], a['hz'])
            return 'Macro "%s": press %s -> %s, %d steps' % (a.get('name', ''), a['src'], a.get('mode'), len(a.get('steps', [])))

        def refresh():
            lb.delete(0, 'end')
            for a in P['actions']:
                lb.insert('end', desc(a))

        def rem():
            for i in reversed(lb.curselection()):
                P['actions'].pop(i)
            refresh()
        ttk.Button(f, text='Remove selected action', command=rem).pack(anchor='w', padx=8)

        # --- turbo
        lf = ttk.LabelFrame(f, text=' Turbo (rapid fire) ')
        lf.pack(fill='x', padx=8, pady=6)
        r = ttk.Frame(lf)
        r.pack(fill='x', padx=6, pady=4)
        sv, tv, hv = tk.StringVar(value='A'), tk.StringVar(value='A'), tk.StringVar(value='10')
        ttk.Label(r, text='Hold').pack(side='left')
        ttk.Combobox(r, textvariable=sv, values=E.SRC, state='readonly', width=9).pack(side='left', padx=3)
        ttk.Label(r, text='press').pack(side='left')
        ttk.Combobox(r, textvariable=tv, values=E.OUT_NAMES, state='readonly', width=9).pack(side='left', padx=3)
        ttk.Label(r, text='times/sec').pack(side='left')
        ttk.Spinbox(r, from_=1, to=30, width=4, textvariable=hv).pack(side='left', padx=3)

        def add_turbo():
            try:
                hz = max(1.0, min(30.0, float(hv.get())))
            except ValueError:
                hz = 10.0
            P['actions'].append({'type': 'Turbo', 'src': sv.get(), 'target': tv.get(), 'hz': hz})
            refresh()
        ttk.Button(r, text='Add turbo', command=add_turbo).pack(side='left', padx=6)

        ttk.Label(f, wraplength=520, text='Macros now have their own editor: open the Macros tab (or click a button '
                  'on the photo, then Record A Macro). Double-click a macro above to edit it.').pack(anchor='w', padx=8, pady=8)

        def dbl(e=None):
            sel = lb.curselection()
            if sel and P['actions'][sel[0]].get('type') == 'Macro':
                self.open_macro(P['actions'][sel[0]]['src'], P['actions'][sel[0]]['src'], sel[0])
        lb.bind('<Double-1>', dbl)
        ttk.Button(f, text='Open the Macros tab', command=lambda: self.nb.select(self.tabs['Macros'])).pack(anchor='w', padx=8)
        refresh()

    def build_light(self):
        f, lb = self.pn['Lightbar'], self.prof['lb']
        ttk.Label(f, text='Color shown on your controller picture. Xbox controllers have no RGB light, and real '
                          'LEDs are not controlled in this version.', wraplength=520).pack(anchor='w', padx=8, pady=6)
        mv = tk.StringVar(value=lb['mode'])
        r = ttk.Frame(f)
        r.pack(fill='x', padx=8)
        ttk.Label(r, text='Mode', width=24).pack(side='left')
        c = ttk.Combobox(r, textvariable=mv, values=['Static color', 'Rainbow', 'Pulse', 'Off'], state='readonly')
        c.pack(side='left')
        c.bind('<<ComboboxSelected>>', lambda e: lb.__setitem__('mode', mv.get()))
        sw = tk.Label(f, width=8, bg='#%02x%02x%02x' % (lb['r'], lb['g'], lb['b']))

        def setcol(rgb):
            lb['r'], lb['g'], lb['b'] = rgb
            lb['mode'] = 'Static color'
            mv.set('Static color')
            sw.configure(bg='#%02x%02x%02x' % rgb)

        def pick():
            c = colorchooser.askcolor(color=sw.cget('bg'), title='Lightbar color')
            if c and c[0]:
                setcol(tuple(int(v) for v in c[0]))
        row = ttk.Frame(f)
        row.pack(fill='x', padx=8, pady=8)
        ttk.Button(row, text='Pick any color...', command=pick).pack(side='left')
        sw.pack(in_=row, side='left', padx=8)
        row2 = ttk.Frame(f)
        row2.pack(fill='x', padx=8)
        for nm, rgb in (('Red', (255, 0, 0)), ('Orange', (255, 122, 0)), ('Yellow', (255, 230, 0)), ('Green', (0, 255, 60)),
                        ('Cyan', (0, 229, 255)), ('Blue', (0, 80, 255)), ('Purple', (155, 48, 255)),
                        ('Pink', (255, 47, 168)), ('White', (255, 255, 255))):
            b = tk.Button(row2, bg='#%02x%02x%02x' % rgb, width=3, relief='flat', command=lambda c=rgb: setcol(c))
            b.pack(side='left', padx=2)
        Slider(f, 'Brightness', lb, 'bright', 0, 100, 1).pack(fill='x', padx=8, pady=6)
        Slider(f, 'Effect Speed', lb, 'speed', 1, 100, 1).pack(fill='x', padx=8)

    def _build_macros(self):
        t = self.tabs['Macros']
        top = ttk.Frame(t)
        top.pack(fill='x', padx=8, pady=8)
        ttk.Label(top, text='Trigger button').pack(side='left')
        self.mtrig = tk.StringVar(value='P1')
        ttk.Combobox(top, textvariable=self.mtrig, values=E.SRC, state='readonly', width=12).pack(side='left', padx=4)
        ttk.Button(top, text='New macro...', style='Accent.TButton',
                   command=lambda: self.open_macro(self.mtrig.get(), self.mtrig.get())).pack(side='left', padx=6)
        ttk.Button(top, text='Edit selected', command=self.edit_macro).pack(side='left')
        ttk.Button(top, text='Delete selected', command=self.del_macro).pack(side='left', padx=6)
        ttk.Label(t, text='Macros in the current profile (double-click to edit). Press Save on the Profiles tab '
                          'to keep them.').pack(anchor='w', padx=8)
        self.mlist = tk.Listbox(t, height=16, font=('Segoe UI', 10))
        self.mlist.pack(fill='both', expand=True, padx=8, pady=8)
        self.mlist.bind('<Double-1>', lambda e: self.edit_macro())
        self.canv.append(self.mlist)
        self.refresh_macros()

    def refresh_macros(self):
        self.midx = []
        self.mlist.delete(0, 'end')
        for i, a in enumerate(self.prof['actions']):
            if a.get('type') == 'Macro':
                self.midx.append(i)
                self.mlist.insert('end', '%s    trigger: %s    mode: %s    %d steps' % (
                    a.get('name', 'macro'), a['src'], MODE_LBL.get(a.get('mode'), a.get('mode')), len(a.get('steps', []))))

    def open_macro(self, src, label, idx=None):
        if self.macroed is not None:
            try:
                self.macroed.close()
            except tk.TclError:
                pass
        self.macroed = MacroEditor(self, src, label, idx)

    def edit_macro(self):
        sel = self.mlist.curselection()
        if not sel:
            self.say('Select a macro in the list first.')
            return
        idx = self.midx[sel[0]]
        self.open_macro(self.prof['actions'][idx]['src'], self.prof['actions'][idx]['src'], idx)

    def del_macro(self):
        sel = self.mlist.curselection()
        if sel:
            self.prof['actions'].pop(self.midx[sel[0]])
            self.build_profile_panels()

    def toggle_overlay(self):
        if self.overlay is not None:
            try:
                self.overlay.destroy()
            except tk.TclError:
                pass
            self.overlay = None
            return
        self.overlay = Overlay(self)

    def _poll_hh(self):
        self.hh_state = hidhide.cloak_on() if hidhide.installed() else None

    def apply_cloak(self):
        """Hide the real controller from games only while Prada is feeding them the virtual one."""
        if not self.cfg.get('auto_cloak') or not hidhide.installed():
            return
        on = any(self.slot(i)['active'] for i in range(4))
        if on and not hidhide.app_registered(sys.executable):
            hidhide.register_app(sys.executable)
        hidhide.set_cloak(on)
        self.say('HidHide: real controller is now %s.' % ('HIDDEN from games (they see the Prada virtual one)' if on else 'visible to games'))

    def _proc_running(self, exe):
        if sys.platform != 'win32':
            return None
        try:
            out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq %s' % exe], capture_output=True, text=True,
                                 timeout=8, creationflags=0x08000000).stdout
            return exe.lower() in out.lower()
        except Exception:
            return None

    def _svc_running(self, name):
        if sys.platform != 'win32':
            return None
        try:
            out = subprocess.run(['sc', 'query', name], capture_output=True, text=True, timeout=5,
                                 creationflags=0x08000000).stdout
            return 'RUNNING' in out
        except Exception:
            return None

    def health(self, test=None):
        snap = self.engine.snap
        pads = snap['pads']
        it = []
        if snap.get('error'):
            it.append(('bad', 'The input engine crashed. Open the Log tab and send me the text.'))
        if not pads:
            it.append(('bad', 'No controller detected. Plug it in, press any button, wait 3 seconds, then check again.'))
        for p in pads:
            r = p['raw']
            it.append(('ok', 'Controller %d: %s  -  %s  (reading via %s)' % (p['slot'] + 1, p['name'], p.get('conn', 'connected'), p.get('src', 'SDL'))))
            it.append(('info', 'Right now: LS %+.2f %+.2f   RS %+.2f %+.2f   LT %.2f   RT %.2f   buttons: %s' % (
                r[0], r[1], r[2], r[3], r[4], r[5], ', '.join(sorted(p['pressed'])) or 'none')))
            it.append(('info', 'Move both sticks and pull both triggers, then press Check again: these numbers must change. '
                               'If they stay 0.00, Windows is not sending them (cable, other mode, or driver problem).'))
        if snap.get('sdl') is False and snap.get('xi') is not None:
            it.append(('warn', 'PlayStation / Switch / generic pad support (SDL) did not start. Xbox-style pads still work through XInput.'))
        if self._proc_running('steam.exe'):
            it.append(('info', 'Steam is running. Steam Input can stay ON (fine). For Prada to work with it: hide your REAL controller '
                               'from Steam with HidHide (do not add steam.exe to the HidHide allow list) and click Start output, so '
                               'Steam only sees Prada\'s virtual controller. Steam will say "Xbox 360 controller connected" - that is '
                               'Prada\'s virtual one and is normal. To check Steam receives it: Steam > Settings > Controller > '
                               'Controller Settings > pick the controller > Test Device Inputs, and move the sticks.'))
        if test is not None:
            if test['works']:
                it.append(('ok', 'VIRTUAL CONTROLLER TEST PASSED: Windows sees the Prada virtual controller and its buttons, stick and '
                                 'trigger respond. If a game still says "switch to keyboard and mouse", the problem is on the game side: '
                                 'HidHide hiding the pad, Steam Input, or the in-game Input Device setting.'))
            elif not test['driver']:
                it.append(('bad', 'VIRTUAL CONTROLLER TEST FAILED: the controller driver is missing or broken (%s). Settings tab > '
                                  '"Install controller driver", finish it, restart Windows, test again.' % test['error']))
            elif not test['seen']:
                it.append(('bad', 'VIRTUAL CONTROLLER TEST FAILED: the driver started but Windows never showed the virtual controller. '
                                  'Restart Windows; if it still fails, reinstall the driver (Settings tab).'))
            else:
                it.append(('bad', 'VIRTUAL CONTROLLER TEST FAILED: Windows sees the virtual controller (slot %s) but its inputs '
                                  'did not register. Send me this report.' % (test['index'] + 1)))
        if self.is_admin() is False:
            it.append(('info', 'Prada is not running as administrator. Games that run as administrator ignore keyboard / mouse actions and '
                               'macros sent by a normal program (controller output is not affected). Settings > Restart Prada as administrator.'))
        sc0 = self.slot(0)
        if sc0['active'] and pads:
            cl2 = hidhide.cloak_on() if hidhide.installed() else None
            if not hidhide.installed() or cl2 is False:
                it.append(('bad', 'The game can probably see TWO controllers: your real one AND Prada\'s virtual one. That causes doubled or '
                                  'jerky camera movement and inputs that seem to cut out when you press other buttons. Fix: install HidHide, '
                                  'hide your real controller (Devices tab), allow Prada, then click Start output. The Overlay button shows '
                                  'what you press versus what Prada sends.'))
        it.append(('ok' if sc0['active'] else 'warn',
                   'Start output is ON for controller 1.' if sc0['active'] else
                   'Start output is OFF. Games only see the changed controller after you click "Start output".'))
        vi = self.engine.vinfo
        if vi['ok'] is False:
            it.append(('bad', 'The virtual controller could not start: %s  ->  Settings tab > "Install controller driver", '
                              'finish it, restart Windows.' % vi['error']))
        elif vi['ok']:
            it.append(('ok', 'The virtual controller started (games can see it).'))
        else:
            it.append(('info', 'Virtual controller not started yet (click Start output to test it).'))
        v = self._svc_running('ViGEmBus')
        if v is not None:
            it.append(('ok' if v else 'bad', 'ViGEmBus driver is running.' if v else
                       'ViGEmBus driver is NOT installed/running. Settings tab > "Install controller driver", then restart Windows.'))
        if hidhide.installed():
            cl = hidhide.cloak_on()
            reg = hidhide.app_registered(sys.executable)
            if cl and not sc0['active']:
                it.append(('bad', 'HidHide is HIDING your real controller from games but Start output is OFF, so games '
                                  '(like Call of Duty) see NO controller and say "switch to keyboard and mouse". '
                                  'Click "Show real controller to games" below, or click Start output.'))
            elif cl:
                it.append(('ok', 'HidHide is hiding the real controller; games should see only the Prada virtual controller.'))
            else:
                it.append(('info', 'HidHide is installed but not hiding anything right now (games can see your real controller).'))
            if cl:
                it.append(('info', 'HidHide hides each connection SEPARATELY: your controller over Bluetooth and over the USB cable are '
                                   'two different devices. After you plug in the cable, open HidHide Configuration Client > Devices and '
                                   'tick the controller entries that appear for the cable too. Plug the cable in BEFORE you click Start '
                                   'output and launch the game, and do not switch cable/Bluetooth during a match.'))
            if cl and not reg:
                it.append(('bad', 'Prada is not on the HidHide allow list, so Prada cannot see the controller either. '
                                  'Click "Allow Prada in HidHide".'))
        else:
            it.append(('info', 'HidHide is not installed (optional).'))
        report = '\n'.join('[%s] %s' % (k.upper(), s) for k, s in it)
        w = tk.Toplevel(self)
        w.title('Check my setup')
        w.configure(bg=self.theme()['bg'])
        w.transient(self)
        w.geometry('%dx%d' % (self.sc(900), self.sc(520)))
        col = {'ok': '#3ddc84', 'warn': '#ffb020', 'bad': '#ff5a5a', 'info': self.theme()['mu']}
        for k, s in it:
            tk.Label(w, text=('OK   ' if k == 'ok' else 'FIX  ' if k == 'bad' else 'NOTE ' if k == 'warn' else '     ') + s,
                     fg=col[k], bg=self.theme()['bg'], justify='left', anchor='w', wraplength=self.sc(850),
                     font=('Segoe UI', 10)).pack(fill='x', padx=12, pady=3)

        def cp():
            self.clipboard_clear()
            self.clipboard_append(report + '\n\n' + self.diag_text())
            self.say('Report copied. Paste it into the chat.')
        def hh(fn, msg):
            def go():
                fn()
                self.say(msg)
                w.destroy()
                self.health()
            return go
        if hidhide.installed():
            r = ttk.Frame(w)
            r.pack(pady=6)
            ttk.Button(r, text='Show real controller to games', command=hh(lambda: hidhide.set_cloak(False),
                       'HidHide off: games can see your real controller.')).pack(side='left', padx=4)
            ttk.Button(r, text='Hide real controller from games', command=hh(lambda: hidhide.set_cloak(True),
                       'HidHide on: games only see the Prada virtual controller.')).pack(side='left', padx=4)
            ttk.Button(r, text='Allow Prada in HidHide', command=hh(lambda: hidhide.register_app(sys.executable),
                       'Prada added to the HidHide allow list.')).pack(side='left', padx=4)
        ttk.Button(w, text='Test the virtual controller (takes 3 seconds)',
                   command=lambda: (self.say('Testing the virtual controller...'), w.destroy(), self.health(self.engine.selftest()))).pack(pady=4)
        ttk.Button(w, text='Copy report (send this to me)', style='Accent.TButton', command=cp).pack(pady=12)

    def _build_test(self):
        t = self.tabs['Input Test']
        self.tinfo = tk.StringVar(value='No controller found.')
        ttk.Label(t, textvariable=self.tinfo, wraplength=self.sc(1100), justify='left').pack(anchor='w', padx=8, pady=8)
        bf = ttk.LabelFrame(t, text=' Raw buttons (what Windows reports; lights up when pressed) ')
        bf.pack(fill='x', padx=8, pady=4)
        self.rawhost = ttk.Frame(bf)
        self.rawhost.pack(fill='x', padx=6, pady=6)
        self.rawlbls, self.rawcache = [], []
        self.tdata = tk.StringVar()
        ttk.Label(t, textvariable=self.tdata, justify='left', font=('Consolas', 10)).pack(anchor='w', padx=8, pady=4)
        lf = ttk.LabelFrame(t, text=' Learn a button (use this when a button, like a GameSir back button, does not show up) ')
        lf.pack(fill='x', padx=8, pady=8)
        r = ttk.Frame(lf)
        r.pack(fill='x', padx=6, pady=6)
        ttk.Label(r, text='Make the next button I press act as').pack(side='left')
        self.ltarget = tk.StringVar(value='P1')
        ttk.Combobox(r, textvariable=self.ltarget, values=['P1', 'P2', 'P3', 'P4', 'Share', 'Touchpad', 'Guide'],
                     state='readonly', width=10).pack(side='left', padx=6)
        ttk.Button(r, text='Learn', style='Accent.TButton', command=self.start_learn).pack(side='left')
        ttk.Button(r, text='Delete selected', command=self.del_learn).pack(side='left', padx=8)
        self.lstat = ttk.Label(lf, text='')
        self.lstat.pack(anchor='w', padx=6)
        self.llist = tk.Listbox(lf, height=4)
        self.llist.pack(fill='x', padx=6, pady=6)
        self.canv.append(self.llist)
        ttk.Button(t, text='Copy diagnostics (send this to me if a button is missing)', command=self.copy_diag).pack(anchor='w', padx=8, pady=6)
        self.refresh_learned()

    def start_learn(self):
        self.engine.learn = self.ltarget.get()
        self.lstat.configure(text='Now press the button on your controller...')

    def refresh_learned(self):
        self.llist.delete(0, 'end')
        self.lkeys = []
        for name, m in self.cfg['rawmap'].items():
            for tgt, sp in m.items():
                self.lkeys.append((name, tgt))
                self.llist.insert('end', '%s:  raw %s -> %s' % (name, ('button %d' % sp['b']) if 'b' in sp else
                                                                 ('hat %d %s' % (sp['h'][0], tuple(sp['h'][1:]))), tgt))

    def del_learn(self):
        sel = self.llist.curselection()
        if sel:
            name, tgt = self.lkeys[sel[0]]
            self.cfg['rawmap'][name].pop(tgt, None)
            self.save()
            self.refresh_learned()

    def diag_text(self):
        p = next((q for q in self.engine.snap['pads'] if q['slot'] == 0), None)
        if not p:
            return 'No controller found.'
        d = p['diag']
        vp = ('%04x:%04x' % (d['vid'], d['pid'])) if d['vid'] is not None else 'unknown'
        return ('Controller: %s\nReading via: %s\nDetected as: %s\nVendor:Product = %s\nGUID: %s\nKnown to SDL as a standard controller: %s\n'
                'Raw buttons: %d  axes: %d  hats: %d\nPressed now: %s\nRaw buttons down: %s' % (
                    p['name'], p.get('src', 'SDL'), KINDS.get(p['kind'], p['kind']), vp, d['guid'], 'yes' if d['mapped'] else 'NO',
                    len(d['raw']['b']), len(d['raw']['a']), len(d['raw']['h']), ', '.join(sorted(p['pressed'])) or '-',
                    [i for i, v in enumerate(d['raw']['b']) if v]))

    def copy_diag(self):
        self.clipboard_clear()
        self.clipboard_append(self.diag_text())
        self.say('Diagnostics copied. Paste them into the chat.')

    def update_test(self):
        if self.engine.learned:
            name, tgt, spec = self.engine.learned
            self.engine.learned = None
            self.cfg['rawmap'].setdefault(name, {})[tgt] = spec
            self.save()
            self.refresh_learned()
            self.lstat.configure(text='Learned! That button now acts as %s.' % tgt)
        if self.nb.index(self.nb.select()) != 3:
            return
        self.tinfo.set(self.diag_text())
        p = next((q for q in self.engine.snap['pads'] if q['slot'] == 0), None)
        raw = p['diag']['raw'] if p else {'b': [], 'a': [], 'h': []}
        if len(self.rawlbls) != len(raw['b']):
            for w in self.rawlbls:
                w.destroy()
            self.rawlbls = [tk.Label(self.rawhost, text=str(i), width=4, relief='groove') for i in range(len(raw['b']))]
            for i, w in enumerate(self.rawlbls):
                w.grid(row=i // 16, column=i % 16, padx=2, pady=2)
            self.rawcache = [None] * len(self.rawlbls)
        th = self.theme()
        for i, v in enumerate(raw['b']):
            if self.rawcache[i] != v:
                self.rawcache[i] = v
                self.rawlbls[i].configure(bg=th['ac'] if v else th['pn'], fg=th['at'] if v else th['tx'])
        self.tdata.set('Axes: %s\nHats: %s' % (raw['a'], raw['h']))

    def _build_look(self):
        t = self.tabs['Controller Look']
        top = ttk.Frame(t)
        top.pack(fill='x', padx=8, pady=6)
        ttk.Label(top, text='Controller').pack(side='left')
        self.lookslot = tk.StringVar(value='1')
        ttk.Combobox(top, textvariable=self.lookslot, values=['1', '2', '3', '4'], state='readonly', width=3).pack(side='left', padx=4)
        ttk.Label(top, text='Pick the picture it should use. Games see an Xbox 360 controller (or DualShock 4 for '
                            'PlayStation looks).', wraplength=800).pack(side='left', padx=8)
        grid = ttk.Frame(t)
        grid.pack(fill='both', expand=True, padx=8)
        self.thumbs = []
        for n, (k, name) in enumerate(KINDS.items()):
            f = ttk.Frame(grid)
            f.grid(row=n // 5, column=n % 5, padx=4, pady=4)
            c = Pic(f, self, self.sc(210))
            c.load(k)
            c.bind('<Button-1>', lambda e, k=k: self.set_look(k))
            c.bind('<Motion>', lambda e: None)
            c.pack()
            self.canv.append(c)
            ttk.Button(f, text=name, command=lambda k=k: self.set_look(k)).pack(fill='x')

    def set_look(self, kind):
        sc = self.slot(int(self.lookslot.get()) - 1)
        sc['look'] = kind
        sc['out'] = 'ds4' if kind in ('ds4', 'ds5', 'edge') else 'x360'
        self.save()
        self.sig = None
        self.say('Controller %s now looks like: %s (output: %s)' % (self.lookslot.get(), KINDS[kind], OUT_LABEL[sc['out']]))

    def _build_auto(self):
        t = self.tabs['Auto Profiles']
        ttk.Label(t, text='When one of these programs is running, its profile is used on every controller.').pack(anchor='w', padx=8, pady=6)
        r = ttk.Frame(t)
        r.pack(fill='x', padx=8)
        self.aexe, self.aprof = tk.StringVar(), tk.StringVar(value='default')
        ttk.Entry(r, textvariable=self.aexe, width=24).pack(side='left')
        self.acombo = ttk.Combobox(r, textvariable=self.aprof, values=list(self.profiles), state='readonly', width=16)
        self.acombo.pack(side='left', padx=4)
        ttk.Button(r, text='Add', command=self.auto_add).pack(side='left')
        ttk.Button(r, text='Remove selected', command=self.auto_del).pack(side='left', padx=4)
        self.alist = tk.Listbox(t, height=12)
        self.alist.pack(fill='x', padx=8, pady=8)
        self.canv.append(self.alist)
        self.auto_fill()

    def auto_fill(self):
        self.alist.delete(0, 'end')
        for a in self.cfg['auto']:
            self.alist.insert('end', '%s  ->  %s' % (a['exe'], a['profile']))

    def auto_add(self):
        if self.aexe.get().strip():
            self.cfg['auto'].append({'exe': self.aexe.get().strip().lower(), 'profile': self.aprof.get()})
            self.aexe.set('')
            self.auto_fill()
            self.save()

    def auto_del(self):
        for i in reversed(self.alist.curselection()):
            self.cfg['auto'].pop(i)
        self.auto_fill()
        self.save()

    def auto_check(self):
        try:
            import psutil
            names = {(p.info['name'] or '').lower() for p in psutil.process_iter(['name'])}
            hit = next((a['profile'] for a in self.cfg['auto'] if a['exe'] in names), None)
            for i in range(4):
                sc = self.slot(i)
                if hit and sc['profile'] != hit and hit in self.profiles:
                    sc.setdefault('base', sc['profile'])
                    sc['profile'] = hit
                    self.log('Auto profile: %s' % hit)
                elif not hit and sc.get('base'):
                    sc['profile'] = sc.pop('base')
        except Exception:
            pass
        self.after(3000, self.auto_check)

    def _build_settings(self):
        t = self.tabs['Settings']
        f = ttk.Frame(t)
        f.pack(anchor='nw', padx=12, pady=12)
        r = ttk.Frame(f)
        r.pack(anchor='w', pady=4)
        ttk.Label(r, text='Theme', width=20).pack(side='left')
        tv = tk.StringVar(value=self.cfg['theme'])
        c = ttk.Combobox(r, textvariable=tv, values=list(THEMES), state='readonly', width=26)
        c.pack(side='left')
        c.bind('<<ComboboxSelected>>', lambda e: (self.cfg.__setitem__('theme', tv.get()), self.apply_theme(), self.save()))
        r = ttk.Frame(f)
        r.pack(anchor='w', pady=4)
        ttk.Label(r, text='Polling rate (Hz)', width=20).pack(side='left')
        pv = tk.StringVar(value=str(self.cfg['poll']))
        c = ttk.Combobox(r, textvariable=pv, values=['125', '250', '500', '1000'], state='readonly', width=8)
        c.pack(side='left')
        c.bind('<<ComboboxSelected>>', lambda e: (self.cfg.__setitem__('poll', int(pv.get())),
                                                  setattr(self.engine, 'hz', int(pv.get())), self.save()))
        for key, text in (('true_black', 'True black background (two-tone themes; default is a softer charcoal)'),
                          ('flip_ds4_y', 'DualShock 4 output: flip stick up/down (only if sticks are inverted in a game)'),
                          ('auto_cloak', 'Auto-hide my real controller from games while Start output is on, show it again when it stops or Prada closes (needs HidHide)')):
            v = tk.IntVar(value=int(self.cfg[key]))

            def cmd(k=key, v=v):
                self.cfg[k] = bool(v.get())
                self.engine.flip_ds4_y = self.cfg['flip_ds4_y']
                self.apply_theme()
                self.save()
            ttk.Checkbutton(f, text=text, variable=v, command=cmd).pack(anchor='w', pady=2)
        v = tk.IntVar(value=int(self.cfg['sdl_xbox']))
        ttk.Checkbutton(f, text='Advanced: read Xbox pads through SDL instead of Windows XInput (restart the app; only '
                                'for Elite paddles / Xbox button - can break third-party pads)', variable=v,
                        command=lambda: (self.cfg.__setitem__('sdl_xbox', bool(v.get())), self.save())).pack(anchor='w', pady=2)
        ttk.Label(f, wraplength=self.sc(760), text='Prada DS4Windows %s. Not made by or connected to Microsoft, Sony, Valve or '
                  'Activision. Using turbo or macros in online games can get you banned.' % VERSION).pack(anchor='w', pady=6)
        ttk.Button(f, text='Restart Prada as administrator (needed when a game runs as admin and ignores keys / mouse)',
                   command=self.restart_admin).pack(anchor='w', pady=4)
        ttk.Button(f, text='Install controller driver (ViGEmBus)', command=self.install_driver).pack(anchor='w', pady=8)
        ttk.Label(f, wraplength=760, text='\nIMPORTANT: so games do not see your real controller AND the virtual one, hide '
                  'the real one with HidHide (see README.txt). Settings live here: %s' % DATA).pack(anchor='w')

    def install_driver(self):
        import ctypes
        try:
            import vgamepad
            base = os.path.dirname(vgamepad.__file__)
        except Exception as e:
            self.say('vgamepad is missing: %r' % e)
            return
        found = [os.path.join(d, f) for d, _, fs in os.walk(base) for f in fs
                 if f.lower().startswith('vigembus') and f.lower().endswith(('.msi', '.exe'))]
        found.sort(key=lambda p: 'x64' not in p.lower())
        if not found:
            self.say('Driver installer not found. Download ViGEmBus (Nefarius) from GitHub and install it.')
            return
        p = found[0]
        if p.lower().endswith('.msi'):
            ctypes.windll.shell32.ShellExecuteW(None, 'runas', 'msiexec.exe', '/i "%s"' % p, None, 1)
        else:
            ctypes.windll.shell32.ShellExecuteW(None, 'runas', p, None, None, 1)
        self.say('Driver installer started - finish it, then restart Windows.')

    # ---- profile actions
    def select_profile(self, name):
        self.cur = name
        self.nv.set(name)
        self.build_profile_panels()

    def save_profile(self):
        new = self.nv.get().strip() or self.cur
        if new != self.cur:
            self.profiles[new] = self.profiles.pop(self.cur)
            for i in range(4):
                if self.slot(i)['profile'] == self.cur:
                    self.slot(i)['profile'] = new
            self.cur = new
        self.refresh_profile_lists()
        self.save()
        self.say('Saved profile "%s"' % self.cur)

    def export_profile(self):
        from tkinter import filedialog
        f = filedialog.asksaveasfilename(defaultextension='.json', initialfile=self.cur + '.prada.json',
                                         filetypes=[('Prada profile', '*.json')])
        if f:
            json.dump({'app': 'PradaDS4Windows', 'version': VERSION, 'name': self.cur, 'profile': self.prof},
                      open(f, 'w'), indent=1)
            self.say('Profile "%s" exported. Send that file to a friend.' % self.cur)

    def import_profile(self):
        from tkinter import filedialog
        f = filedialog.askopenfilename(filetypes=[('Prada profile', '*.json')])
        if not f:
            return
        try:
            d = json.load(open(f))
            p = d['profile']
            assert isinstance(p, dict) and 'ls' in p
        except Exception:
            self.say('That file is not a Prada profile.')
            return
        base = name = str(d.get('name', 'imported'))
        n = 2
        while name in self.profiles:
            name = '%s (%d)' % (base, n)
            n += 1
        self.profiles[name] = E.fix_profile(p)
        self.cur = name
        self.refresh_profile_lists()
        self.build_profile_panels()
        self.save()
        self.say('Imported profile "%s".' % name)

    def is_admin(self):
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return None

    def restart_admin(self):
        try:
            params = '' if getattr(sys, 'frozen', False) else '"%s"' % os.path.abspath(sys.argv[0])
            if ctypes.windll.shell32.ShellExecuteW(None, 'runas', sys.executable, params, None, 1) > 32:
                self.close()
        except Exception as ex:
            self.say('Could not restart as administrator: %r' % ex)

    def welcome(self):
        if self.cfg.get('welcomed'):
            return
        self.cfg['welcomed'] = True
        self.save()
        w = tk.Toplevel(self)
        w.title('Welcome to Prada DS4Windows')
        w.configure(bg=self.theme()['bg'])
        w.transient(self)
        w.geometry('%dx%d' % (self.sc(760), self.sc(520)))
        steps = ('1.  Plug in your controller (cable or Bluetooth) and press any button.\n\n'
                 '2.  Open the Controllers tab. Your controller should appear with its photo.\n\n'
                 '3.  Click "Check my setup". Fix anything it marks FIX (it explains how).\n\n'
                 '4.  Click "Start output" so games see your changed controller, then start your game and choose '
                 'the controller as normal.\n\n'
                 '5.  Optional: install HidHide to hide your real controller so games do not see two controllers.\n\n'
                 'Dead zones, curves, remaps, keyboard and mouse actions and macros are in the Profiles and Macros tabs. '
                 'You can export a profile and send it to a friend.\n\n'
                 'Note: using turbo or macros in online games can get you banned. Prada DS4Windows is not made by or '
                 'connected to Microsoft, Sony, Valve or Activision.')
        tk.Label(w, text=steps, justify='left', anchor='nw', wraplength=self.sc(700), bg=self.theme()['bg'],
                 fg=self.theme()['tx'], font=('Segoe UI', 11)).pack(fill='both', expand=True, padx=20, pady=16)
        r = ttk.Frame(w)
        r.pack(pady=12)
        ttk.Button(r, text='Check my setup now', style='Accent.TButton',
                   command=lambda: (w.destroy(), self.health())).pack(side='left', padx=6)
        ttk.Button(r, text='Close', command=w.destroy).pack(side='left', padx=6)

    def new_profile(self):
        n = 'profile %d' % (len(self.profiles) + 1)
        self.profiles[n] = E.new_profile()
        self.cur = n
        self.refresh_profile_lists()
        self.build_profile_panels()
        self.save()

    def del_profile(self):
        if len(self.profiles) < 2:
            return
        self.profiles.pop(self.cur)
        for i in range(4):
            if self.slot(i)['profile'] == self.cur:
                self.slot(i)['profile'] = next(iter(self.profiles))
        self.cur = next(iter(self.profiles))
        self.refresh_profile_lists()
        self.build_profile_panels()
        self.save()

    def refresh_profile_lists(self):
        names = list(self.profiles)
        self.pcombo.configure(values=names)
        self.acombo.configure(values=names)
        self.pv.set(self.cur)
        self.nv.set(self.cur)
        self.sig = None

    def apply_preset(self):
        p = PRESETS.get(self.presetv.get())
        if p is None:
            return
        d = E.new_profile()
        for k in ('ls', 'rs', 'l2', 'r2'):
            self.prof[k].update(d[k])
            self.prof[k].update(p)
        self.build_profile_panels()

    def use_profile(self):
        self.slot(int(self.slotv.get()) - 1)['profile'] = self.cur
        self.save()
        self.sig = None
        self.say('Controller %s now uses profile "%s"' % (self.slotv.get(), self.cur))

    # ---- remap table
    def fill_tree(self):
        self.tree.delete(*self.tree.get_children())
        sm = self.prof.get('smap', {})
        for s in E.SRC:
            self.tree.insert('', 'end', iid=s, values=(s, map_label(self.prof['map'].get(s, 'Default')),
                                                       map_label(sm[s]) if s in sm else ''))

    def tree_select(self, e):
        sel = self.tree.selection()
        if sel:
            self.tv.set(map_label(self.prof['map'].get(sel[0], 'Default')))

    def set_map(self, e=None):
        sel = self.tree.selection()
        if sel:
            self.prof['map'][sel[0]] = self.tv.get()
            self.fill_tree()
            self.tree.selection_set(sel[0])

    def look_kind(self):
        p0 = next((q for q in self.engine.snap['pads'] if q['slot'] == 0), None)
        return self.slot(0).get('look') or (p0['kind'] if p0 else 'series')

    def open_dialog(self, src=None, name=None):
        if src is None:
            sel = self.tree.selection()
            if not sel:
                return
            src = sel[0]
        if self.dlg is not None:
            try:
                self.dlg.destroy()
            except tk.TclError:
                pass
        self.dlg = ActionDialog(self, src, name or src)

    def pic_click(self, src, name):
        if src and self.tree.exists(src):
            self.tree.selection_set(src)
            self.tree.see(src)
            self.open_dialog(src, name)

    # ---- theme
    def apply_theme(self):
        t, s, sc = self.theme(), self.style, self.sc
        self.configure(bg=t['bg'])
        s.configure('.', background=t['bg'], foreground=t['tx'], fieldbackground=t['pn'], bordercolor=t['ln'],
                    lightcolor=t['ln'], darkcolor=t['ln'], troughcolor=t['ln'], insertcolor=t['tx'],
                    font=('Segoe UI', 10))
        s.configure('TLabelframe', background=t['bg'], bordercolor=t['ln'])
        s.configure('TLabelframe.Label', background=t['bg'], foreground=t['ac'], font=('Segoe UI', 10, 'bold'))
        s.configure('TNotebook', background=t['bg'], bordercolor=t['ln'])
        s.configure('TNotebook.Tab', background=t['pn'], foreground=t['mu'], padding=(sc(16), sc(7)))
        s.map('TNotebook.Tab', background=[('selected', t['ac'])], foreground=[('selected', t['at'])])
        s.configure('TButton', background=t['pn'], foreground=t['tx'], padding=(sc(12), sc(5)),
                    bordercolor=t['ln'], focuscolor=t['pn'])
        s.map('TButton', background=[('active', t['ln'])], foreground=[('active', t['tx'])])
        s.configure('Accent.TButton', background=t['ac'], foreground=t['at'], font=('Segoe UI', 10, 'bold'))
        s.map('Accent.TButton', background=[('active', t['ac'])], foreground=[('active', t['at'])])
        s.configure('Key.TButton', padding=(sc(2), sc(6)), font=('Segoe UI', 9))
        for w in ('TCheckbutton', 'TRadiobutton'):
            s.configure(w, background=t['bg'], foreground=t['tx'], indicatorcolor=t['pn'])
            s.map(w, background=[('active', t['bg'])], indicatorcolor=[('selected', t['ac'])])
        s.configure('TCombobox', fieldbackground=t['pn'], background=t['ln'], foreground=t['tx'],
                    arrowcolor=t['tx'], bordercolor=t['ln'], lightcolor=t['pn'], darkcolor=t['pn'], padding=sc(4))
        s.map('TCombobox', fieldbackground=[('readonly', t['pn'])], foreground=[('readonly', t['tx'])],
              selectbackground=[('readonly', t['pn'])], selectforeground=[('readonly', t['tx'])],
              background=[('active', t['ln'])])
        s.configure('TSpinbox', fieldbackground=t['pn'], foreground=t['tx'], background=t['ln'], arrowcolor=t['tx'],
                    bordercolor=t['ln'], lightcolor=t['pn'], darkcolor=t['pn'])
        s.configure('TEntry', fieldbackground=t['pn'], foreground=t['tx'], bordercolor=t['ln'],
                    lightcolor=t['pn'], darkcolor=t['pn'])
        s.configure('Horizontal.TScale', background=t['ac'], troughcolor=t['ln'], bordercolor=t['ln'],
                    lightcolor=t['ac'], darkcolor=t['ac'], sliderlength=sc(24), sliderthickness=sc(18))
        s.configure('Vertical.TScrollbar', background=t['ln'], troughcolor=t['pn'], bordercolor=t['pn'],
                    arrowcolor=t['tx'], lightcolor=t['ln'], darkcolor=t['ln'])
        s.configure('Treeview', background=t['pn'], fieldbackground=t['pn'], foreground=t['tx'], rowheight=sc(28),
                    bordercolor=t['ln'])
        s.map('Treeview', background=[('selected', t['ac'])], foreground=[('selected', t['at'])])
        s.configure('Treeview.Heading', background=t['ln'], foreground=t['tx'], font=('Segoe UI', 10, 'bold'),
                    relief='flat')
        self.option_add('*TCombobox*Listbox.background', t['pn'])
        self.option_add('*TCombobox*Listbox.foreground', t['tx'])
        self.option_add('*TCombobox*Listbox.selectBackground', t['ac'])
        self.option_add('*TCombobox*Listbox.selectForeground', t['at'])
        for c in self.canv:
            try:
                c.configure(bg=t['pn'], highlightbackground=t['ln'], highlightthickness=1)
                if isinstance(c, (tk.Text, tk.Listbox)):
                    c.configure(fg=t['tx'], selectbackground=t['ac'], selectforeground=t['at'])
            except tk.TclError:
                pass
        sig = (t['pn'], t['ac'])
        if sig != self._tsig:
            self._tsig = sig
            for p in list(self.pics):
                try:
                    p.gl.clear()
                    if p.kind:
                        p.load(p.kind, True)
                except tk.TclError:
                    self.pics.remove(p)

    # ---- main loop
    def tick(self):
        try:
            while True:
                m = self.logq.get_nowait()
                self.logbox.configure(state='normal')
                self.logbox.insert('end', m + '\n')
                self.logbox.see('end')
                self.logbox.configure(state='disabled')
        except queue.Empty:
            pass
        snap = self.engine.snap
        pads = snap['pads']
        sig = (tuple((p['slot'], p['name']) for p in pads), tuple(str(self.slot(i).get('look')) for i in range(4)))
        if sig != self.sig:
            self.sig = sig
            self.rebuild_cards(pads)
        act = any(self.slot(i)['active'] for i in range(4))
        if act and not pads:
            if self.nopad_since is None:
                self.nopad_since = time.time()
            elif time.time() - self.nopad_since > 4:
                msg = ('Start output is ON but Prada cannot see your real controller, so the game gets nothing. If you use '
                       'HidHide, Prada must be on its allow list.')
                if hidhide.installed() and time.time() - self.hh_fix > 30:
                    self.hh_fix = time.time()
                    hidhide.register_app(sys.executable)
                    msg += ' I just added this Prada to the allow list: unplug and replug the controller.'
                else:
                    msg += ' Check my setup > "Allow Prada in HidHide" or "Show real controller to games".'
                self.banner.configure(text=msg, bg=self.theme()['bg'])
                if not self.banner_on:
                    self.banner.pack(fill='x', padx=8, pady=4, before=self.cardhost)
                    self.banner_on = True
        else:
            self.nopad_since = None
            if self.banner_on:
                self.banner.pack_forget()
                self.banner_on = False
        t = time.time()
        for c in self.cards:
            p = next((q for q in pads if q['slot'] == c['slot']), None)
            lb = self.provider(c['slot'])[0]['lb']
            col = lb_color(lb, t)
            if p:
                r = p['raw']
                pr = set(p['pressed'])
                if r[4] > .1:
                    pr.add('LT')
                if r[5] > .1:
                    pr.add('RT')
                c['pic'].update_state(pr, r[:4], col)
                c['live'].configure(text='Connection: %s   Output to games: %s   Reading via: %s\nLS %+.2f %+.2f   RS %+.2f %+.2f   LT %.2f   RT %.2f' % (
                    p.get('conn', '?'), 'ON' if p['out'] else 'off', p.get('src', 'SDL'), r[0], r[1], r[2], r[3], r[4], r[5]))
            else:
                c['pic'].update_state(set(), (0, 0, 0, 0), col)
        p0 = next((q for q in pads if q['slot'] == 0), None)
        if self.rec is not None and p0:
            self.rec.append((time.time(), set(p0['pressed'])))
        if self.macroed is not None and p0:
            self.macroed.feed(set(p0['pressed']))
        self.update_test()
        if any(self.slot(i)['active'] for i in range(4)) and time.time() - self.hh_poll > 5:
            self.hh_poll = time.time()
            threading.Thread(target=self._poll_hh, daemon=True).start()
        if self.overlay is not None:
            p_ = next((q for q in pads if q['slot'] == 0), None)
            warn = ''
            if p_ and p_.get('out') and (not hidhide.installed() or self.hh_state is False):
                warn = 'The game may see TWO controllers (your real one + Prada). That doubles / jerks movement. Hide the real one with HidHide.'
            try:
                self.overlay.refresh(snap, warn)
            except tk.TclError:
                self.overlay = None
        look = self.slot(0).get('look') or (p0['kind'] if p0 else 'series')
        self.ppic.load(look)
        lb = self.prof['lb']
        if p0:
            pr0 = set(p0['pressed'])
            if p0['raw'][4] > .1:
                pr0.add('LT')
            if p0['raw'][5] > .1:
                pr0.add('RT')
            self.ppic.update_state(pr0, p0['raw'][:4], lb_color(lb, t))
        else:
            self.ppic.update_state(set(), (0, 0, 0, 0), lb_color(lb, t))
        if self.nb.index(self.nb.select()) == 1 and p0:
            raw = p0['raw']
            vals = {'ls': math.hypot(raw[0], raw[1]), 'rs': math.hypot(raw[2], raw[3]), 'l2': raw[4], 'r2': raw[5]}
            for cv, key in self.graphs:
                self.draw_graph(cv, self.prof[key], vals[key])
        elif self.nb.index(self.nb.select()) == 1:
            for cv, key in self.graphs:
                self.draw_graph(cv, self.prof[key], 0)
        if self.note and time.time() < self.note[1]:
            msg = self.note[0]
        elif snap.get('error'):
            msg = 'Engine error - see the Log tab'
        else:
            msg = 'Controllers: %d   Engine loop: %d Hz' % (len(pads), snap['hz'])
        self.status.configure(text=msg)
        self.after(33, self.tick)

    def draw_graph(self, cv, c, m):
        th = self.theme()
        cv.delete('all')
        cv.configure(bg=th['pn'])
        w, h = int(cv['width']), int(cv['height'])
        cv.create_rectangle(0, 0, c['dz'] / 100.0 * w, h, fill=th['ln'], outline='')
        pts = []
        for x in range(0, w + 1, 4):
            pts += [x, h - E.shape(x / float(w), c) * h]
        cv.create_line(*pts, fill=th['ac'], width=2)
        m = min(1.0, m)
        y = h - E.shape(m, c) * h
        cv.create_oval(m * w - 4, y - 4, m * w + 4, y + 4, fill=th['ac'], outline='')

    def close(self):
        self.save()
        if self.cfg.get('auto_cloak') and hidhide.installed():
            hidhide.set_cloak(False)        # never leave your controller hidden when Prada is closed
        self.engine.stop()
        self.engine.join(1.0)
        self.destroy()


if __name__ == '__main__':
    App().mainloop()
