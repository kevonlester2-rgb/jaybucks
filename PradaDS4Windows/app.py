"""Prada DS4Windows - GUI. Run with run.bat (or: python app.py)."""
import colorsys
import json
import math
import os
import queue
import time
import tkinter as tk
from tkinter import colorchooser, ttk

from PIL import Image, ImageTk

import engine as E

DATA = os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), 'PradaDS4Windows')
os.makedirs(DATA, exist_ok=True)
CFG_FILE = os.path.join(DATA, 'config.json')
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

STICK = [('dzt', 'Dead Zone Type', 's', ['Radial', 'Axial']), ('dz', 'Dead Zone', 'r', 0, 100, .1),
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
THEMES['Solid Black'] = T('#050505', '#111111', '#2c2c2c', '#f2f2f2', '#8a8a8a', '#ffffff', '#000000')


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
    """Controller photo with hover / press highlighting."""

    def __init__(self, master, app, width=420, on_click=None):
        super().__init__(master, width=width, height=10, highlightthickness=0, bg='#000000')
        self.app, self.W, self.on_click = app, width, on_click
        self.kind, self.hot, self.hover, self.sel, self.cache = None, [], None, None, None
        self.pressed, self.sticks, self.lbcol = set(), (0, 0, 0, 0), None
        self.bind('<Motion>', self._motion)
        self.bind('<Leave>', lambda e: self._set_hover(None))
        self.bind('<Button-1>', self._click)

    def load(self, kind):
        if kind == self.kind:
            return
        self.kind, self.hot, self.cache = kind, [], None
        self.delete('all')
        path = E.res('assets/%s.jpg' % kind)
        if not os.path.exists(path):
            self.configure(height=int(self.W * .6))
            self.create_text(self.W // 2, int(self.W * .3), text='%s\n(no photo yet)' % KINDS.get(kind, kind),
                             fill='#888888', justify='center', font=('Segoe UI', 12))
            return
        im = Image.open(path)
        self.H = int(self.W * im.height / im.width)
        self.configure(height=self.H)
        self.photo = ImageTk.PhotoImage(im.resize((self.W, self.H), Image.LANCZOS))
        self.create_image(0, 0, image=self.photo, anchor='nw')
        for i, name, x, y, d, *r in HOT['HS'][kind]:
            w = d / 100.0 * self.W
            h = w * (r[0] if r else 1)
            self.hot.append((i, name, x / 100.0 * self.W, y / 100.0 * self.H, w, h, E.src_of(kind, i)))

    def _find(self, x, y):
        best = None
        for hp in self.hot:
            i, name, cx, cy, w, h, src = hp
            if ((x - cx) / (w / 2.0)) ** 2 + ((y - cy) / (h / 2.0)) ** 2 <= 1:
                if best is None or w * h < best[4] * best[5]:
                    best = hp
        return best

    def _motion(self, e):
        self._set_hover(self._find(e.x, e.y))

    def _set_hover(self, hp):
        self.hover = hp
        self.configure(cursor='hand2' if hp else '')
        self.draw()

    def _click(self, e):
        hp = self._find(e.x, e.y)
        if hp and self.on_click:
            self.sel = hp[0]
            self.on_click(hp[6], hp[1])
            self.draw()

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
        acc = self.app.theme()['ac']
        for i, name, cx, cy, w, h, src in self.hot:
            bx = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
            if src and src in self.pressed:
                try:
                    self.create_oval(*bx, fill=acc, stipple='gray50', outline=acc, width=2, tags='hl')
                except tk.TclError:
                    self.create_oval(*bx, outline=acc, width=3, tags='hl')
            if i in (10, 11):
                s = self.sticks
                ox, oy = (s[0], s[1]) if i == 10 else (s[2], s[3])
                self.create_oval(cx + ox * w * .3 - 3, cy + oy * h * .3 - 3, cx + ox * w * .3 + 3,
                                 cy + oy * h * .3 + 3, fill=acc, outline='', tags='hl')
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
            self.create_oval(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, outline=acc, width=3, tags='hl')
            self.create_text(self.W // 2, 12, text=name, fill=acc, font=('Segoe UI', 11, 'bold'), tags='hl')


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
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Prada DS4Windows')
        self.geometry('1240x800')
        self.canv, self.graphs, self.cards, self.sig, self.note = [], [], [], None, None
        self.logq = queue.Queue()
        self.cfg = {'theme': 'Green & black', 'poll': 250, 'pure_black': True, 'hidapi_xbox': True,
                    'flip_ds4_y': False, 'slots': {}, 'auto': []}
        self.profiles = {'default': E.new_profile()}
        self._load()
        self.cur = 'default' if 'default' in self.profiles else next(iter(self.profiles))
        for i in range(4):
            self.slot(i)
        self.engine = E.Engine(self.provider, self.log, self.cfg['hidapi_xbox'])
        self.engine.hz = self.cfg['poll']
        self.engine.flip_ds4_y = self.cfg['flip_ds4_y']
        self.engine.start()
        self.style = ttk.Style(self)
        self.style.theme_use('clam')
        self._build()
        self.apply_theme()
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.after(50, self.tick)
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

    def log(self, msg):
        self.logq.put('%s  %s' % (time.strftime('%H:%M:%S'), msg))

    def theme(self):
        t = dict(THEMES.get(self.cfg['theme'], THEMES['Green & black']))
        if self.cfg['pure_black'] and not self.cfg['theme'].startswith(('Solid', 'NVIDIA', 'Damascus', 'Gold', 'Forest')):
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
        names = ['Controllers', 'Profiles', 'Controller Look', 'Auto Profiles', 'Settings', 'Log']
        self.tabs = {}
        for n in names:
            f = ttk.Frame(self.nb)
            self.nb.add(f, text=n)
            self.tabs[n] = f
        self._build_controllers()
        self._build_profiles()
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
        ttk.Label(t, text='Plug in a controller or press any button. Click "Start output" so games see your '
                           'changed controller.', wraplength=1100).pack(anchor='w', padx=8, pady=6)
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
            pic = Pic(f, self, 430)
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
        self.ppic = Pic(left, self, 460, on_click=self.pic_click)
        self.canv.append(self.ppic)
        self.ppic.load('series')
        self.ppic.pack()
        ttk.Label(left, text='Click a button on the photo (or a row) to remap it.').pack(anchor='w', pady=4)
        self.tree = ttk.Treeview(left, columns=('src', 'dst'), show='headings', height=12)
        self.tree.heading('src', text='Button')
        self.tree.heading('dst', text='Sends')
        self.tree.column('src', width=120)
        self.tree.column('dst', width=160)
        self.tree.pack(fill='x')
        self.tree.bind('<<TreeviewSelect>>', self.tree_select)
        rb = ttk.Frame(left)
        rb.pack(fill='x', pady=4)
        self.tv = tk.StringVar(value='Default')
        self.tcombo = ttk.Combobox(rb, textvariable=self.tv, values=E.TARGETS, state='readonly', width=16)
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
            cv = tk.Canvas(lf, width=360, height=110, highlightthickness=1)
            cv.pack(pady=4)
            self.canv.append(cv)
            self.graphs.append((cv, key))
            self.fields(lf, self.prof[key], sch)
        self.build_actions()
        self.build_light()
        f = self.pn['Other']
        ttk.Label(f, text='Rumble from games is passed to your real controller.').pack(anchor='w', padx=8, pady=6)
        Slider(f, 'Rumble Strength', self.prof['ot'], 'rumble', 0, 100, .1).pack(fill='x', padx=8, pady=4)
        ttk.Label(f, text='Gyro, touchpad and real lightbar LEDs are not in this version.').pack(anchor='w', padx=8, pady=6)
        self.fill_tree()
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
        ttk.Label(f, text='Turbo: while you hold a button, it presses and releases automatically.',
                  wraplength=520).pack(anchor='w', padx=8, pady=6)
        r = ttk.Frame(f)
        r.pack(fill='x', padx=8)
        sv, tv, hv = tk.StringVar(value='A'), tk.StringVar(value='A'), tk.StringVar(value='10')
        ttk.Label(r, text='Hold').pack(side='left')
        ttk.Combobox(r, textvariable=sv, values=E.OUT_NAMES, state='readonly', width=10).pack(side='left', padx=3)
        ttk.Label(r, text='press').pack(side='left')
        ttk.Combobox(r, textvariable=tv, values=E.OUT_NAMES, state='readonly', width=10).pack(side='left', padx=3)
        ttk.Label(r, text='times/sec').pack(side='left')
        ttk.Spinbox(r, from_=1, to=30, width=4, textvariable=hv).pack(side='left', padx=3)
        lb = tk.Listbox(f, height=8)
        self.canv.append(lb)

        def refresh():
            lb.delete(0, 'end')
            for a in self.prof['actions']:
                lb.insert('end', 'Turbo: hold %s -> %s @ %s/s' % (a['src'], a['target'], a['hz']))

        def add():
            try:
                hz = max(1.0, min(30.0, float(hv.get())))
            except ValueError:
                hz = 10.0
            self.prof['actions'].append({'type': 'Turbo', 'src': sv.get(), 'target': tv.get(), 'hz': hz})
            refresh()

        def rem():
            for i in reversed(lb.curselection()):
                self.prof['actions'].pop(i)
            refresh()
        ttk.Button(r, text='Add', command=add).pack(side='left', padx=6)
        lb.pack(fill='x', padx=8, pady=8)
        ttk.Button(f, text='Remove selected', command=rem).pack(anchor='w', padx=8)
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
            c = Pic(f, self, 220)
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
        for key, text in (('pure_black', 'Pure black background (two-tone themes)'),
                          ('flip_ds4_y', 'DualShock 4 output: flip stick up/down (only if sticks are inverted in a game)')):
            v = tk.IntVar(value=int(self.cfg[key]))

            def cmd(k=key, v=v):
                self.cfg[k] = bool(v.get())
                self.engine.flip_ds4_y = self.cfg['flip_ds4_y']
                self.apply_theme()
                self.save()
            ttk.Checkbutton(f, text=text, variable=v, command=cmd).pack(anchor='w', pady=2)
        v = tk.IntVar(value=int(self.cfg['hidapi_xbox']))
        ttk.Checkbutton(f, text='Better Xbox support: Xbox button + Elite paddles (restart the app to apply)', variable=v,
                        command=lambda: (self.cfg.__setitem__('hidapi_xbox', bool(v.get())), self.save())).pack(anchor='w', pady=2)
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
        for s in E.SRC:
            self.tree.insert('', 'end', iid=s, values=(s, self.prof['map'].get(s, 'Default')))

    def tree_select(self, e):
        sel = self.tree.selection()
        if sel:
            self.tv.set(self.prof['map'].get(sel[0], 'Default'))

    def set_map(self, e=None):
        sel = self.tree.selection()
        if sel:
            self.prof['map'][sel[0]] = self.tv.get()
            self.tree.item(sel[0], values=(sel[0], self.tv.get()))

    def pic_click(self, src, name):
        if src and self.tree.exists(src):
            self.tree.selection_set(src)
            self.tree.see(src)

    # ---- theme
    def apply_theme(self):
        t, s = self.theme(), self.style
        self.configure(bg=t['bg'])
        s.configure('.', background=t['bg'], foreground=t['tx'], fieldbackground=t['pn'], bordercolor=t['ln'],
                    lightcolor=t['ln'], darkcolor=t['ln'], troughcolor=t['pn'], font=('Segoe UI', 9))
        s.configure('TLabelframe', background=t['bg'], bordercolor=t['ln'])
        s.configure('TLabelframe.Label', background=t['bg'], foreground=t['ac'])
        s.configure('TNotebook', background=t['bg'])
        s.configure('TNotebook.Tab', background=t['pn'], foreground=t['mu'], padding=(12, 5))
        s.map('TNotebook.Tab', background=[('selected', t['ac'])], foreground=[('selected', t['at'])])
        s.configure('TButton', background=t['pn'], foreground=t['tx'], padding=(8, 3))
        s.map('TButton', background=[('active', t['ln'])])
        s.configure('Accent.TButton', background=t['ac'], foreground=t['at'])
        s.map('Accent.TButton', background=[('active', t['ac'])])
        s.configure('TCheckbutton', background=t['bg'], foreground=t['tx'])
        s.map('TCheckbutton', background=[('active', t['bg'])])
        s.configure('Treeview', background=t['pn'], fieldbackground=t['pn'], foreground=t['tx'])
        s.map('Treeview', background=[('selected', t['ac'])], foreground=[('selected', t['at'])])
        s.configure('Treeview.Heading', background=t['ln'], foreground=t['tx'])
        self.option_add('*TCombobox*Listbox.background', t['pn'])
        self.option_add('*TCombobox*Listbox.foreground', t['tx'])
        for c in self.canv:
            try:
                if isinstance(c, Pic):
                    continue
                c.configure(bg=t['pn'])
                if isinstance(c, (tk.Text, tk.Listbox)):
                    c.configure(fg=t['tx'], highlightbackground=t['ln'])
                else:
                    c.configure(highlightbackground=t['ln'])
            except tk.TclError:
                pass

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
        t = time.time()
        for c in self.cards:
            p = next((q for q in pads if q['slot'] == c['slot']), None)
            lb = self.provider(c['slot'])[0]['lb']
            col = lb_color(lb, t)
            if p:
                c['pic'].update_state(p['pressed'], p['proc'][:4], col)
                c['live'].configure(text='Output to games: %s   Xbox button: %s' % (
                    'ON' if p['out'] else 'off', 'pressed' if 'Guide' in p['pressed'] else 'not pressed'))
            else:
                c['pic'].update_state(set(), (0, 0, 0, 0), col)
        p0 = next((q for q in pads if q['slot'] == 0), None)
        look = self.slot(0).get('look') or (p0['kind'] if p0 else 'series')
        self.ppic.load(look)
        lb = self.prof['lb']
        if p0:
            self.ppic.update_state(p0['pressed'], p0['proc'][:4], lb_color(lb, t))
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
        w, h = 360, 110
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
        self.engine.stop()
        self.engine.join(1.0)
        self.destroy()


if __name__ == '__main__':
    App().mainloop()
