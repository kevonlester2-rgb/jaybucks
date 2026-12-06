"""Keyboard / mouse output for Windows (SendInput). On other systems it only records (for tests)."""
import sys

IS_WIN = sys.platform == 'win32'
RECORD = []

KEYS = {}
for _c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789':
    KEYS[_c] = ord(_c)
for _i in range(1, 13):
    KEYS['F%d' % _i] = 0x6F + _i
for _i in range(10):
    KEYS['Num%d' % _i] = 0x60 + _i
KEYS.update({'Esc': 0x1B, 'Tab': 0x09, 'Caps': 0x14, 'LShift': 0xA0, 'RShift': 0xA1, 'LCtrl': 0xA2, 'RCtrl': 0xA3,
             'LAlt': 0xA4, 'RAlt': 0xA5, 'LWin': 0x5B, 'RWin': 0x5C, 'Space': 0x20, 'Enter': 0x0D, 'BkSpace': 0x08,
             '`': 0xC0, '-': 0xBD, '=': 0xBB, '[': 0xDB, ']': 0xDD, '\\': 0xDC, ';': 0xBA, "'": 0xDE, ',': 0xBC,
             '.': 0xBE, '/': 0xBF, 'Ins': 0x2D, 'Del': 0x2E, 'Home': 0x24, 'End': 0x23, 'PgUp': 0x21, 'PgDn': 0x22,
             'Left': 0x25, 'Up': 0x26, 'Right': 0x27, 'Down': 0x28, 'Prt': 0x2C, 'Scl': 0x91, 'Brk': 0x13,
             'NumLock': 0x90, 'Num*': 0x6A, 'Num+': 0x6B, 'Num-': 0x6D, 'Num/': 0x6F, 'Num.': 0x6E, 'NumEnter': 0x0D,
             'Play/Pause': 0xB3, 'Stop': 0xB2, 'Prev': 0xB1, 'Next': 0xB0, 'Vol+': 0xAF, 'Vol-': 0xAE, 'Mute': 0xAD})
EXT = {'RCtrl', 'RAlt', 'Ins', 'Del', 'Home', 'End', 'PgUp', 'PgDn', 'Left', 'Up', 'Right', 'Down', 'Prt', 'NumEnter',
       'Num/', 'LWin', 'RWin', 'NumLock', 'Play/Pause', 'Stop', 'Prev', 'Next', 'Vol+', 'Vol-', 'Mute'}
MOUSE_BTN = {'Mouse Left': (0x0002, 0x0004, 0), 'Mouse Right': (0x0008, 0x0010, 0), 'Mouse Middle': (0x0020, 0x0040, 0),
             'Mouse X1': (0x0080, 0x0100, 1), 'Mouse X2': (0x0080, 0x0100, 2)}
WHEEL = {'Wheel Up': 120, 'Wheel Down': -120}
MOVE = {'Mouse Move Up': (0, -1), 'Mouse Move Down': (0, 1), 'Mouse Move Left': (-1, 0), 'Mouse Move Right': (1, 0)}


def prefix(name, scan=False):
    if name in MOUSE_BTN or name in WHEEL:
        return 'M:' + name
    if name in MOVE:
        return 'MM:' + name
    return ('KS:' if scan else 'K:') + name


if IS_WIN:
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [('wVk', wintypes.WORD), ('wScan', wintypes.WORD), ('dwFlags', wintypes.DWORD),
                    ('time', wintypes.DWORD), ('dwExtraInfo', ctypes.c_size_t)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [('dx', wintypes.LONG), ('dy', wintypes.LONG), ('mouseData', wintypes.DWORD),
                    ('dwFlags', wintypes.DWORD), ('time', wintypes.DWORD), ('dwExtraInfo', ctypes.c_size_t)]

    class _U(ctypes.Union):
        _fields_ = [('ki', KEYBDINPUT), ('mi', MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [('type', wintypes.DWORD), ('u', _U)]

    def _send(inp):
        user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def _key(vk, name, scan, up):
        inp = INPUT()
        inp.type = 1
        flags = 0x0002 if up else 0
        sc = user32.MapVirtualKeyW(vk, 0) if scan else 0
        if scan and sc:
            inp.u.ki.wScan, flags = sc, flags | 0x0008
        else:
            inp.u.ki.wVk = vk
        if name in EXT:
            flags |= 0x0001
        inp.u.ki.dwFlags = flags
        _send(inp)

    def _mouse(flags, data=0, dx=0, dy=0):
        inp = INPUT()
        inp.type = 0
        inp.u.mi.dx, inp.u.mi.dy = dx, dy
        inp.u.mi.mouseData = data & 0xFFFFFFFF
        inp.u.mi.dwFlags = flags
        _send(inp)


def press(k):
    kind, _, name = k.partition(':')
    if not IS_WIN:
        RECORD.append(('down', k))
        return
    if kind in ('K', 'KS') and name in KEYS:
        _key(KEYS[name], name, kind == 'KS', False)
    elif kind == 'M':
        if name in MOUSE_BTN:
            d, u, x = MOUSE_BTN[name]
            _mouse(d, x)
        elif name in WHEEL:
            _mouse(0x0800, WHEEL[name])


def release(k):
    kind, _, name = k.partition(':')
    if not IS_WIN:
        RECORD.append(('up', k))
        return
    if kind in ('K', 'KS') and name in KEYS:
        _key(KEYS[name], name, kind == 'KS', True)
    elif kind == 'M' and name in MOUSE_BTN:
        d, u, x = MOUSE_BTN[name]
        _mouse(u, x)


_acc = [0.0, 0.0]


def move_xy(dx, dy):
    _acc[0] += dx
    _acc[1] += dy
    ix, iy = int(_acc[0]), int(_acc[1])
    _acc[0] -= ix
    _acc[1] -= iy
    if (ix or iy):
        if IS_WIN:
            _mouse(0x0001, 0, ix, iy)
        else:
            RECORD.append(('move', (ix, iy)))


def move(k, px):
    d = MOVE.get(k.partition(':')[2])
    if d:
        move_xy(d[0] * px, d[1] * px)
