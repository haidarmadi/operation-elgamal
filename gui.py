#!/usr/bin/env python3
"""Operation ElGamal: the game window (Tkinter).

Run it from the folder that holds all the game files:

    python gui.py              menu: play the missions or learn how ElGamal works
    python gui.py --teacher    every mission unlocked (rehearsals, live demo)
    python gui.py --level 4    open straight on mission 4 (5 = bonus); turns on teacher mode
    python gui.py --learn      open straight on the "Learn ElGamal" lessons

Keys: F11 full screen, Esc leaves full screen, Ctrl + / Ctrl - change the size,
Ctrl 0 resets it. In teacher mode, keys 1 to 5 jump to a mission.

Two parts:
- Missions: a short story with Alice, Bob and Eve (the player). One big button
  at a time. "Show me the math" opens a panel with the real numbers.
  Every rule lives in game_engine.py; this file only draws and forwards clicks.
- Learn ElGamal: seven small pages that walk through clock math, key
  generation, encryption, decryption, Eve's attack and hybrid ElGamal, with
  small numbers the player can change.

Standard library only. The bonus mission and the hybrid "try it" buttons also
need the cryptography package (pip install cryptography).
"""
from __future__ import annotations

import argparse
import math
import random
import sys
import traceback
from dataclasses import dataclass

if sys.version_info < (3, 8):
    sys.exit('Operation ElGamal needs Python 3.8 or newer.')

try:
    import tkinter as tk
    import tkinter.font as tkfont
except ImportError:
    sys.exit('Tkinter is missing from this Python. On macOS with Homebrew run '
             '"brew install python-tk"; on Ubuntu run "sudo apt install python3-tk". '
             'The installers from python.org include it.')

GAME_FILES = ('key_generation.py', 'encryption.py', 'decryption.py',
              'hybrid_encryption.py', 'hybrid_decryption.py', 'missions.py',
              'attacker.py', 'game_engine.py', 'gui.py')

try:
    import attacker
    import game_engine as ge
    import missions
    from key_generation import FFDHE3072, generate_keys
except ImportError as exc:
    sys.exit(f'Could not load the game files ({exc}).\n'
             f'Put these files together in one folder and run gui.py from there:\n  '
             + '\n  '.join(GAME_FILES))

from game_engine import ALICE, BOB, EVE, GAME, GameEngine, GameError, short_number

# Pillow draws shapes with smooth (anti-aliased) edges. Without it the game still
# runs, with Tk's plain canvas shapes.
try:
    from PIL import Image, ImageDraw, ImageTk
    HAVE_PIL = True
except ImportError:
    HAVE_PIL = False

# ---------------------------------------------------------------------------
# Colours and fonts
# ---------------------------------------------------------------------------
# Clean academic theme: cool grey page, white cards, one indigo accent.
BG = '#F5F6FA'          # page
CARD = '#FFFFFF'
LINE = '#E3E6EE'        # hairlines and card borders
TEXT = '#1F2433'
MUTED = '#6B7285'
FAINT = '#C4C8D4'
HEADER = '#1E1B4B'      # top navigation bar
HEADER_TEXT = '#A5A8E0'
PRIMARY = '#4F46E5'     # the one accent colour
ALICE_C = '#2563EB'     # blue
BOB_C = '#7C3AED'       # violet
EVE_C = '#EA580C'       # orange
SUN = '#D97706'         # amber: hints and stars
ORANGE = '#D97706'
PINK = '#DB2777'
GOOD = '#059669'
GOOD_BG = '#ECFDF5'
BAD = '#E11D48'
BAD_BG = '#FFF1F2'
HINT_BG = '#FFFBEB'
GREY_BTN = '#64748B'

ROLE_COLOR = {ALICE: ALICE_C, BOB: BOB_C, EVE: EVE_C, GAME: ORANGE}
ROLE_NAME = {ALICE: 'Alice', BOB: 'Bob', EVE: 'Eve'}
ROLE_JOB = {ALICE: 'Sender', BOB: 'Receiver', EVE: 'Attacker'}

FONT_SPECS = {
    'title': ('round', 42, 'bold'),
    'h1': ('round', 26, 'bold'),
    'h2': ('round', 21, 'bold'),
    'h3': ('round', 17, 'bold'),
    'name': ('round', 12, 'bold'),
    'bubble': ('sans', 16, 'normal'),
    'body': ('sans', 15, 'normal'),
    'bold': ('sans', 15, 'bold'),
    'small': ('sans', 13, 'normal'),
    'small_bold': ('sans', 13, 'bold'),
    'tiny': ('sans', 11, 'normal'),
    'button_big': ('round', 16, 'bold'),
    'button': ('round', 14, 'bold'),
    'button_small': ('round', 12, 'bold'),
    'number': ('round', 26, 'bold'),
    'mono': ('mono', 14, 'normal'),
    'mono_small': ('mono', 12, 'normal'),
    'mono_big': ('mono', 20, 'bold'),
}
# Headings use a semibold sans when the system has one (no rounded or comic fonts).
ROUND_FAMILIES = ('Segoe UI Semibold', 'SF Pro Display', 'Helvetica Neue', 'Inter',
                  'Segoe UI', 'Noto Sans', 'DejaVu Sans')
SANS_FAMILIES = ('Segoe UI', 'SF Pro Text', 'Helvetica Neue', 'Inter', 'Noto Sans',
                 'DejaVu Sans', 'Helvetica', 'Arial')
MONO_FAMILIES = ('Cascadia Mono', 'Consolas', 'SF Mono', 'Menlo', 'DejaVu Sans Mono',
                 'Liberation Mono', 'Courier New')
FONT = {}               # filled in by App

# Level 3: keys tried per animation frame, and the pause between frames.
SEARCH_CHUNK = 400
SEARCH_DELAY_MS = 15

# ---------------------------------------------------------------------------
# Words for kids. The engine's own (more technical) texts appear in the
# "Show me the math" panel.
# ---------------------------------------------------------------------------
KID_TITLES = {1: 'Tiny Numbers', 2: 'Bigger Numbers', 3: 'Computer Power',
              4: 'Giant Numbers', 5: 'The Super Lock'}
KID_BLURBS = {1: 'Guess Bob\'s secret from four choices.',
              2: 'Many more secrets. Find a clue!',
              3: 'Let a computer try them all.',
              4: 'Real-size numbers. Can Eve win?',
              5: 'Catch Eve changing a letter.'}
KID_LESSONS = {
    1: 'Tiny numbers are easy to guess. There were only 21 secrets to try!',
    2: 'Checking a guess is quick. Finding the right one is hard, unless a clue leaks!',
    3: 'A computer tries 65,061 secrets in a blink. More secrets means more work for Eve.',
    4: 'With giant numbers, Eve would need far longer than the age of the universe. '
       'Real ElGamal keeps secrets safe!',
    5: 'The super lock is fast for long letters, and its seal shows when someone '
       'changed the letter.',
}
KID_HINTS = {
    1: ('Each number makes a different lock number. The right one makes 8.',
        'Just try them! The game tells you what each one makes.',
        'Psst... the answer is 6.'),
    2: ("Bob's note says: \"My secret is a multiple of 7 between 100 and 150.\" "
        'All four choices fit, so test them.',
        'The right one makes the lock number 66.',
        'Psst... it is 7 × 18 = 126.'),
    3: ('65,061 numbers is too many for you, but easy for a computer.',
        'Press "Let the computer try".'),
    4: ('The lock number has 925 digits. Think how many secrets that makes!',
        'Follow the big button: Bob makes keys, Alice sends, Bob opens, then Eve tries.'),
    5: ('The super lock always uses fresh, giant keys.',
        'Change one letter, then let Bob open it. Watch what happens!'),
}
TAKEAWAYS = (
    ('Tiny Numbers', KID_LESSONS[1]),
    ('Bigger Numbers', KID_LESSONS[2]),
    ('Computer Power', KID_LESSONS[3]),
    ('Giant Numbers', KID_LESSONS[4]),
    ('The Super Lock', KID_LESSONS[5]),
)
LONG_LETTER = '\n\n'.join(
    f'Day {day}: ' + missions.BONUS.secret_message for day in range(1, 11))

MISSION_COLORS = {1: PRIMARY, 2: PRIMARY, 3: PRIMARY, 4: PRIMARY, 5: SUN}

YEAR_SECONDS = attacker.SECONDS_PER_YEAR
LOG_AGE_OF_UNIVERSE = math.log10(attacker.AGE_OF_UNIVERSE_YEARS * YEAR_SECONDS)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def mix(color, other, t):
    """Blend two #rrggbb colours: t=0 gives color, t=1 gives other."""
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(a, b))


def ink_on(color):
    """Dark or white text, whichever reads better on this colour."""
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return TEXT if 0.299 * r + 0.587 * g + 0.114 * b > 0.65 else '#FFFFFF'


def stars_for(points):
    if points is None:
        return 3
    return 3 if points >= 100 else 2 if points >= 80 else 1


def nice_duration(log10_seconds):
    if log10_seconds < -9:
        return 'under 1 ns'
    if log10_seconds < -6:
        return f'{10 ** (log10_seconds + 9):.0f} ns'
    if log10_seconds < -3:
        return f'{10 ** (log10_seconds + 6):.0f} µs'
    if log10_seconds < 0:
        ms = 10 ** (log10_seconds + 3)
        return f'{ms:.1f} ms' if ms < 10 else f'{ms:.0f} ms'
    return attacker.format_duration(log10_seconds)


def rate_text(rate):
    if rate >= 1e12 and math.log10(rate) % 1 < 1e-9:
        return 'a trillion' if round(math.log10(rate)) == 12 else attacker.power_of_ten(
            round(math.log10(rate)))
    if rate >= 1e9:
        return attacker.power_of_ten(round(math.log10(rate)))
    if rate >= 1e6:
        return f'{rate / 1e6:.1f} million'
    return f'{rate:,.0f}'


def keys_text(estimate):
    if estimate.log10_keyspace < 7:
        return f'{estimate.keyspace:,}'
    return attacker.power_of_ten(round(estimate.log10_keyspace))


def big(n):
    """A number with commas, or its size if it is too long to read."""
    text = f'{n:,}'
    return text if len(text) <= 22 else f'a {len(str(n))}-digit number'


# ---------------------------------------------------------------------------
# Smooth drawing. With Pillow, shapes are drawn 3-4x larger and scaled down,
# which gives soft, anti-aliased edges; the result is placed on the canvas as
# an image. Without Pillow the same functions fall back to Tk canvas shapes.
# ---------------------------------------------------------------------------
_PHOTOS = {}            # small images are shared, keyed by their look
_PHOTO_LIMIT = 3000


def _rgba(color, alpha=255):
    if not color:
        return None
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5)) + (alpha,)


def _supersample(w, h):
    side = max(w, h)
    return 4 if side <= 260 else 3 if side <= 700 else 2


def _place(c, key, x, y, build, tags=(), anchor='nw'):
    """Put a Pillow image on canvas c, reusing it if the same look was made before."""
    photo = _PHOTOS.get(key)
    if photo is None:
        photo = ImageTk.PhotoImage(build(), master=c)
        if len(_PHOTOS) > _PHOTO_LIMIT:
            _PHOTOS.clear()
        _PHOTOS[key] = photo
    item = c.create_image(round(x), round(y), image=photo, anchor=anchor, tags=tags)
    refs = c.__dict__.setdefault('_photo_refs', {})
    refs[item] = photo                       # keep it alive while it is on screen
    if len(refs) > 200:
        alive = set(c.find_all())
        for dead in [k for k in refs if k not in alive]:
            del refs[dead]
    return item


def _shrink(img, w, h):
    return img.resize((max(1, w), max(1, h)), Image.LANCZOS)


def round_rect(c, x1, y1, x2, y2, r, **kw):
    """A rounded rectangle with smooth corners."""
    fill, outline = kw.get('fill', ''), kw.get('outline', '')
    width, tags = kw.get('width', 1), kw.get('tags', ())
    w, h = round(x2 - x1), round(y2 - y1)
    if HAVE_PIL and w >= 2 and h >= 2:
        r = max(0, min(r, w / 2, h / 2))
        line = width if outline else 0

        def build():
            ss = _supersample(w, h)
            img = Image.new('RGBA', (w * ss, h * ss), (0, 0, 0, 0))
            ImageDraw.Draw(img).rounded_rectangle(
                (0, 0, w * ss - 1, h * ss - 1), radius=r * ss, fill=_rgba(fill),
                outline=_rgba(outline), width=round(line * ss))
            return _shrink(img, w, h)

        return _place(c, ('rr', w, h, round(r, 1), fill, outline, line), x1, y1, build, tags)
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = (x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1)
    kw.setdefault('outline', '')
    return c.create_polygon(pts, smooth=True, **kw)


def oval(c, x1, y1, x2, y2, fill='', outline='', width=1, tags=()):
    """A circle or ellipse with smooth edges."""
    w, h = round(x2 - x1), round(y2 - y1)
    if HAVE_PIL and w >= 2 and h >= 2:
        line = width if outline else 0

        def build():
            ss = _supersample(w, h)
            img = Image.new('RGBA', (w * ss, h * ss), (0, 0, 0, 0))
            ImageDraw.Draw(img).ellipse((0, 0, w * ss - 1, h * ss - 1), fill=_rgba(fill),
                                        outline=_rgba(outline), width=round(line * ss))
            return _shrink(img, w, h)

        return _place(c, ('ov', w, h, fill, outline, line), x1, y1, build, tags)
    return c.create_oval(x1, y1, x2, y2, fill=fill, outline=outline, width=width, tags=tags)


def draw_star(c, cx, cy, r, fill, outline=None, tags=()):
    outline = outline or fill
    if HAVE_PIL and r >= 2:
        size = round(2 * r + 4)

        def build():
            ss = 4
            pts = []
            for i in range(10):
                angle = math.pi / 2 + i * math.pi / 5
                radius = (r if i % 2 == 0 else r * 0.45) * ss
                pts.append((size * ss / 2 + radius * math.cos(angle),
                            size * ss / 2 - radius * math.sin(angle)))
            img = Image.new('RGBA', (size * ss, size * ss), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            d.polygon(pts, fill=_rgba(fill))
            d.line(pts + [pts[0]], fill=_rgba(outline), width=round(1.5 * ss), joint='curve')
            return _shrink(img, size, size)

        return _place(c, ('star', size, fill, outline), cx, cy, build, tags, anchor='center')
    pts = []
    for i in range(10):
        angle = math.pi / 2 + i * math.pi / 5
        radius = r if i % 2 == 0 else r * 0.45
        pts += [cx + radius * math.cos(angle), cy - radius * math.sin(angle)]
    return c.create_polygon(pts, fill=fill, outline=outline, width=2, tags=tags,
                            joinstyle='round')


def draw_padlock(c, x, y, s, color, open_=False, tags=()):
    """Padlock whose body is centred on (x, y)."""
    if HAVE_PIL and s > 0.2:
        w, h = round(34 * s), round(48 * s)

        def build():
            ss = 4
            k = s * ss
            img = Image.new('RGBA', (w * ss, h * ss), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            col, lift = _rgba(color), (7 * k if open_ else 0)
            cx, top = w * ss / 2, 3 * k
            d.arc((cx - 10 * k, top - lift, cx + 10 * k, top + 20 * k - lift), 180, 360,
                  fill=col, width=round(3.5 * k))
            d.line((cx - 10 * k + 1.75 * k, top + 10 * k - lift, cx - 10 * k + 1.75 * k,
                    top + 22 * k), fill=col, width=round(3.5 * k))
            if not open_:
                d.line((cx + 10 * k - 1.75 * k, top + 10 * k, cx + 10 * k - 1.75 * k,
                        top + 22 * k), fill=col, width=round(3.5 * k))
            d.rounded_rectangle((cx - 15 * k, top + 19 * k, cx + 15 * k, top + 42 * k),
                                radius=5 * k, fill=col)
            d.ellipse((cx - 3 * k, top + 26 * k, cx + 3 * k, top + 32 * k), fill=(255,) * 4)
            d.rectangle((cx - 1.2 * k, top + 30 * k, cx + 1.2 * k, top + 36 * k),
                        fill=(255,) * 4)
            return _shrink(img, w, h)

        return _place(c, ('lock', w, h, color, open_), x, y - 22 * s, build, tags,
                      anchor='n')
    lift = 7 * s if open_ else 0
    c.create_arc(x - 9 * s, y - 20 * s - lift, x + 9 * s, y - 2 * s - lift, start=0,
                 extent=180, style='arc', outline=color, width=max(2, 4 * s), tags=tags)
    c.create_line(x - 9 * s, y - 11 * s - lift, x - 9 * s, y - 4 * s, fill=color,
                  width=max(2, 4 * s), tags=tags)
    if not open_:
        c.create_line(x + 9 * s, y - 11 * s, x + 9 * s, y - 4 * s, fill=color,
                      width=max(2, 4 * s), tags=tags)
    c.create_rectangle(x - 14 * s, y - 6 * s, x + 14 * s, y + 14 * s, fill=color, outline='',
                       tags=tags)


def draw_key(c, x, y, s, color, tags=()):
    if HAVE_PIL and s > 0.2:
        w, h = round(76 * s), round(36 * s)

        def build():
            ss = 4
            k = s * ss
            img = Image.new('RGBA', (w * ss, h * ss), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            col, cy = _rgba(color), h * ss / 2
            d.ellipse((3 * k, cy - 14 * k, 31 * k, cy + 14 * k), outline=col,
                      width=round(6 * k))
            d.line((30 * k, cy, 72 * k, cy), fill=col, width=round(6 * k))
            for dx in (54, 66):
                d.line((dx * k, cy, dx * k, cy + 12 * k), fill=col, width=round(5 * k))
            return _shrink(img, w, h)

        return _place(c, ('key', w, h, color), x - 17 * s, y, build, tags, anchor='w')
    c.create_oval(x - 14 * s, y - 14 * s, x + 14 * s, y + 14 * s, outline=color,
                  width=max(2, 6 * s), tags=tags)
    c.create_line(x + 14 * s, y, x + 54 * s, y, fill=color, width=max(2, 7 * s), tags=tags)


# Grown-up, flat-illustration portraits (head and shoulders in a circle).
SKIN = {ALICE: '#EBC3A0', BOB: '#B97E5A', EVE: '#E2B48F'}
HAIR = {ALICE: '#4A2E22', BOB: '#1F2430', EVE: '#2A2522'}
TOP = {ALICE: '#2563EB', BOB: '#4C3A8F', EVE: '#2B3445'}


def _portrait(who, d, mood):
    """A d x d portrait of Alice, Bob or Eve as a Pillow image."""
    ss = 4
    S = d * ss
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    g = ImageDraw.Draw(img)
    ink = _rgba('#1F2433')
    skin, hair, top = _rgba(SKIN[who]), _rgba(HAIR[who]), _rgba(TOP[who])
    tint = _rgba(mix(ROLE_COLOR[who], '#FFFFFF', 0.86))

    def box(x1, y1, x2, y2):
        return (x1 * S, y1 * S, x2 * S, y2 * S)

    g.ellipse(box(0, 0, 1, 1), fill=tint)                                  # background
    if who == ALICE:                                                       # long hair, back
        g.rounded_rectangle(box(0.29, 0.20, 0.71, 0.80), radius=0.2 * S, fill=hair)
    if who == EVE:                                                         # hood, back
        g.ellipse(box(0.24, 0.13, 0.76, 0.74), fill=top)
        g.ellipse(box(0.30, 0.20, 0.70, 0.70), fill=_rgba('#1A202C'))
    g.ellipse(box(0.10, 0.70, 0.90, 1.40), fill=top)                       # shoulders
    if who == BOB:                                                         # shirt collar
        g.polygon([(0.43 * S, 0.70 * S), (0.57 * S, 0.70 * S), (0.5 * S, 0.80 * S)],
                  fill=(255, 255, 255, 255))
    if who == ALICE:                                                       # hair on shoulders
        g.rounded_rectangle(box(0.27, 0.48, 0.36, 0.82), radius=0.05 * S, fill=hair)
        g.rounded_rectangle(box(0.64, 0.48, 0.73, 0.82), radius=0.05 * S, fill=hair)
    if who == EVE:                                                         # hoodie strings
        for x in (0.45, 0.55):
            g.line(box(x, 0.74, x, 0.86), fill=_rgba(EVE_C), width=round(0.012 * S))
    g.rectangle(box(0.445, 0.56, 0.555, 0.72), fill=skin)                  # neck
    g.ellipse(box(0.335, 0.24, 0.665, 0.64), fill=skin)                    # face
    if who == ALICE:                                                       # fringe
        g.chord(box(0.32, 0.20, 0.68, 0.50), 180, 360, fill=hair)
        g.pieslice(box(0.30, 0.20, 0.56, 0.48), 180, 300, fill=hair)
    elif who == BOB:                                                       # short hair
        g.chord(box(0.33, 0.21, 0.67, 0.47), 180, 360, fill=hair)
        g.chord(box(0.355, 0.43, 0.645, 0.645), 10, 170,
                fill=_rgba(mix(SKIN[BOB], HAIR[BOB], 0.3)))                # short beard
    else:                                                                  # Eve: fringe, glasses
        g.chord(box(0.335, 0.22, 0.665, 0.44), 185, 355, fill=hair)
    eye_y = 0.44
    for ex in (0.44, 0.56):                                                # eyes
        g.ellipse(box(ex - 0.014, eye_y - 0.017, ex + 0.014, eye_y + 0.017), fill=ink)
    if who == EVE:                                                         # glasses
        for ex in (0.44, 0.56):
            g.rounded_rectangle(box(ex - 0.048, eye_y - 0.032, ex + 0.048, eye_y + 0.032),
                                radius=0.018 * S, outline=ink, width=round(0.011 * S))
        g.line(box(0.488, eye_y - 0.008, 0.512, eye_y - 0.008), fill=ink,
               width=round(0.01 * S))
    brow = 0.395 - (0.015 if mood == 'surprised' else 0)                   # eyebrows
    lift = 0.012 if mood == 'sad' else 0          # sad: the inner ends go up
    g.line(box(0.41, brow, 0.47, brow - lift), fill=hair, width=round(0.012 * S))
    g.line(box(0.53, brow - lift, 0.59, brow), fill=hair, width=round(0.012 * S))
    w = round(0.011 * S)                                                   # mouth
    if mood == 'surprised':
        g.ellipse(box(0.485, 0.535, 0.515, 0.575), fill=ink)
    elif mood == 'sad':
        g.arc(box(0.46, 0.55, 0.54, 0.61), 200, 340, fill=ink, width=w)
    else:
        g.arc(box(0.455, 0.49, 0.545, 0.56), 25, 155, fill=ink, width=w)
    mask = Image.new('L', (S, S), 0)                                       # round crop
    ImageDraw.Draw(mask).ellipse((0, 0, S - 1, S - 1), fill=255)
    out = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    ImageDraw.Draw(out).ellipse((0, 0, S - 1, S - 1), outline=_rgba(ROLE_COLOR[who]),
                                width=round(0.025 * S))
    return _shrink(out, d, d)


def draw_avatar(c, cx, cy, d, who, mood='happy', tags=()):
    """Round portrait of size d centred on (cx, cy)."""
    d = max(8, round(d))
    if HAVE_PIL:
        return _place(c, ('face', who, d, mood), cx, cy, lambda: _portrait(who, d, mood),
                      tags, anchor='center')
    color = ROLE_COLOR[who]
    c.create_oval(cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2,
                  fill=mix(color, '#FFFFFF', 0.85), outline=color, width=3, tags=tags)
    c.create_text(cx, cy, text=ROLE_NAME[who][0], font=FONT['h1'], fill=color, tags=tags)


def draw_person(c, x, ground, who, s=1.0, mood='happy', label=None, tags='scene'):
    """A portrait standing on `ground`, with a name tag. Returns the top of the portrait."""
    t = (tags,)
    d = 128 * s
    cy = ground - d / 2 - 6
    draw_avatar(c, x, cy, d, who, mood, t)
    if label:
        color = ROLE_COLOR[who]
        tw = FONT['name'].measure(label)
        round_rect(c, x - tw / 2 - 11, ground + 6, x + tw / 2 + 11, ground + 28, 11,
                   fill=color, tags=t)
        c.create_text(x, ground + 17, text=label, font=FONT['name'], fill='#FFFFFF', tags=t)
    return cy - d / 2


def draw_bubble(c, text, tip_x, tip_y, side, max_w, color, tone='normal', tags='bubble'):
    """Speech card whose tail points at (tip_x, tip_y). side: right, left or up."""
    fill = {'normal': CARD, 'oops': BAD_BG, 'good': GOOD_BG, 'hint': HINT_BG}[tone]
    edge = {'normal': mix(color, '#FFFFFF', 0.35), 'oops': BAD, 'good': GOOD, 'hint': SUN}[tone]
    pad, gap = 16, 18
    item = c.create_text(0, 0, text=text, width=max(120, max_w - 2 * pad), anchor='nw',
                         font=FONT['bubble'], fill=TEXT, tags=tags)
    x0, y0, x1, y1 = c.bbox(item)
    bw, bh = (x1 - x0) + 2 * pad, (y1 - y0) + 2 * pad
    width = int(c.winfo_width())
    if side == 'right':
        bx = tip_x - 34
    elif side == 'left':
        bx = tip_x - bw + 34
    else:
        bx = tip_x - bw / 2
    bx = max(10, min(bx, width - bw - 10))
    by = max(10, tip_y - gap - bh)
    round_rect(c, bx, by, bx + bw, by + bh, 14, fill=fill, outline=edge, width=1.5, tags=tags)
    tx = max(bx + 24, min(tip_x + (14 if side == 'right' else -14 if side == 'left' else 0),
                          bx + bw - 24))
    c.create_polygon(tx - 9, by + bh - 1.5, tx + 9, by + bh - 1.5, tip_x, tip_y, fill=fill,
                     outline=edge, width=1.5, tags=tags)
    c.create_line(tx - 7.5, by + bh - 1.5, tx + 7.5, by + bh - 1.5, fill=fill, width=3,
                  tags=tags)
    c.coords(item, bx + pad, by + pad)
    c.tag_raise(item)
    return by


def draw_envelope(c, x, y, s, kind='normal', tags='letter'):
    body = {'normal': '#FFFFFF', 'super': '#FFFBEB', 'tamper': BAD_BG}[kind]
    edge = {'normal': ALICE_C, 'super': SUN, 'tamper': BAD}[kind]
    w, h = 62 * s, 42 * s
    round_rect(c, x - w / 2, y - h / 2, x + w / 2, y + h / 2, 5 * s, fill=body, outline=edge,
               width=1.5, tags=tags)
    c.create_line(x - w / 2 + 3, y - h / 2 + 3, x, y + 2 * s, x + w / 2 - 3, y - h / 2 + 3,
                  fill=edge, width=1.5, tags=tags)
    draw_padlock(c, x, y + 8 * s, 0.45 * s, edge, tags=tags)
    if kind == 'tamper':
        oval(c, x + w / 2 - 8, y - h / 2 - 10, x + w / 2 + 10, y - h / 2 + 8, fill=BAD,
             tags=tags)
        c.create_text(x + w / 2 + 1, y - h / 2 - 1, text='!', font=FONT['small_bold'],
                      fill='#FFFFFF', tags=tags)


# ---------------------------------------------------------------------------
# Widgets
# ---------------------------------------------------------------------------
class Fonts:
    def __init__(self, root):
        families = {name.lower(): name for name in tkfont.families(root)}

        def pick(preferred, fallback):
            for name in preferred:
                if name.lower() in families:
                    return families[name.lower()]
            return tkfont.nametofont(fallback).actual('family')

        kinds = {'round': pick(ROUND_FAMILIES, 'TkDefaultFont'),
                 'sans': pick(SANS_FAMILIES, 'TkDefaultFont'),
                 'mono': pick(MONO_FAMILIES, 'TkFixedFont')}
        self.base = {}
        for name, (kind, px, weight) in FONT_SPECS.items():
            if 'semibold' in kinds[kind].lower():
                weight = 'normal'           # the family is already semibold
            FONT[name] = tkfont.Font(root, family=kinds[kind], size=-px, weight=weight)
            self.base[name] = px

    def zoom(self, factor):
        for name, px in self.base.items():
            FONT[name].configure(size=-max(8, round(px * factor)))


class RoundButton(tk.Canvas):
    """A flat button with softly rounded corners. solid=False gives an outlined one."""

    SIZES = {'big': ('button_big', 11, 22), 'normal': ('button', 8, 16),
             'small': ('button_small', 5, 12)}

    def __init__(self, master, text, command=None, color=ALICE_C, size='normal',
                 solid=True, enabled=True):
        super().__init__(master, bg=master.cget('bg'), highlightthickness=0, bd=0,
                         width=1, height=1)
        self.text, self.command, self.color = text, command, color
        self.size, self.solid, self.enabled = size, solid, enabled
        self.hover = self.pressed = False
        self.bind('<Enter>', lambda e: self._state(hover=True))
        self.bind('<Leave>', lambda e: self._state(hover=False, pressed=False))
        self.bind('<ButtonPress-1>', lambda e: self._state(pressed=True))
        self.bind('<ButtonRelease-1>', self._release)
        self.redraw()

    def set(self, text=None, enabled=None, solid=None, color=None):
        if text is not None:
            self.text = text
        if enabled is not None:
            self.enabled = enabled
        if solid is not None:
            self.solid = solid
        if color is not None:
            self.color = color
        self.redraw()

    def _state(self, **kw):
        for key, value in kw.items():
            setattr(self, key, value)
        self.redraw()

    def _release(self, event):
        was_pressed, self.pressed = self.pressed, False
        inside = 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()
        if self.enabled and was_pressed and inside and self.command:
            self.command()
        try:
            if self.winfo_exists():
                self.redraw()
        except tk.TclError:
            pass

    def redraw(self):
        font_name, pady, padx = self.SIZES[self.size]
        font = FONT[font_name]
        text = self.text.replace('▶', '→').replace('◀', '←')
        w = font.measure(text) + 2 * padx
        h = font.metrics('linespace') + 2 * pady
        self.configure(width=w + 2, height=h + 2,
                       cursor='hand2' if self.enabled else 'arrow')
        self.delete('all')
        if not self.enabled:
            face, ink, edge = '#EEF0F4', '#A3A9B6', ''
        elif self.solid:
            face = mix(self.color, '#000000', 0.22 if self.pressed else 0.10 if self.hover else 0)
            ink, edge = ink_on(self.color), ''
        else:
            face = mix(self.color, '#FFFFFF', 0.86 if self.pressed else 0.93 if self.hover else 1)
            ink = mix(self.color, '#000000', 0.15)
            edge = self.color if self.hover else mix(self.color, '#FFFFFF', 0.55)
        radius = 7 if self.size == 'small' else 9
        round_rect(self, 1, 1, w + 1, h + 1, radius, fill=face, outline=edge, width=1.2)
        self.create_text(w / 2 + 1, h / 2 + 1, text=text, font=font, fill=ink)


class WrapLabel(tk.Label):
    """A label whose text wraps to the width it is given."""

    def __init__(self, master, **kw):
        kw.setdefault('justify', 'left')
        kw.setdefault('anchor', 'w')
        kw.setdefault('bg', master.cget('bg'))
        kw.setdefault('wraplength', 300)
        super().__init__(master, **kw)
        self._width = None
        self.bind('<Configure>', self._rewrap)

    def _rewrap(self, event):
        width = max(event.width - 6, 80)
        if width != self._width:
            self._width = width
            self.configure(wraplength=width)


class InfoText(tk.Text):
    """Read-only text box with coloured parts (used by "Show me the math")."""

    def __init__(self, master, height=10, font='mono_small'):
        super().__init__(master, height=height, width=10, wrap='word', bd=0,
                         relief='flat', highlightthickness=0, padx=12, pady=10,
                         bg='#F8FAFC', fg=TEXT, font=FONT[font], cursor='arrow',
                         spacing1=1, spacing3=2)
        self.tag_configure('head', font=FONT['small_bold'], foreground=MUTED, spacing1=8)
        for name, color in (('alice', ALICE_C), ('bob', BOB_C), ('eve', EVE_C),
                            ('good', GOOD), ('bad', BAD), ('muted', MUTED),
                            ('game', ORANGE)):
            self.tag_configure(name, foreground=color)
        self.configure(state='disabled')

    def set(self, parts, scroll_end=False):
        self.configure(state='normal')
        self.delete('1.0', 'end')
        for text, tag in parts:
            self.insert('end', text, (tag,) if tag else ())
        self.configure(state='disabled')
        if scroll_end:
            self.see('end')


class Stepper(tk.Frame):
    """[ − ]  value  [ + ]  for choosing a small number. values may be a list."""

    def __init__(self, master, label, value, lo, hi, on_change, color, dice=False,
                 values=None):
        bg = master.cget('bg')
        super().__init__(master, bg=bg)
        self.on_change, self.values = on_change, values
        self.lo, self.hi, self.value = lo, hi, value
        tk.Label(self, text=label, font=FONT['small_bold'], fg=MUTED, bg=bg).pack(anchor='w')
        row = tk.Frame(self, bg=bg)
        row.pack(anchor='w')
        RoundButton(row, ' − ', lambda: self.step(-1), color, 'normal', solid=False).pack(
            side='left')
        self.label = tk.Label(row, font=FONT['number'], fg=color, bg=bg, width=4)
        self.label.pack(side='left')
        RoundButton(row, ' + ', lambda: self.step(1), color, 'normal', solid=False).pack(
            side='left')
        if dice:
            RoundButton(row, 'Random', self.roll, color, 'normal', solid=False).pack(
                side='left', padx=(10, 0))
        self.show()

    def options(self):
        return self.values if self.values is not None else range(self.lo, self.hi + 1)

    def set_options(self, value, lo=None, hi=None, values=None):
        self.lo = self.lo if lo is None else lo
        self.hi = self.hi if hi is None else hi
        self.values = values if values is not None else self.values
        self.value = value
        self.show()

    def show(self):
        self.label.configure(text=str(self.value))

    def step(self, direction):
        options = list(self.options())
        i = options.index(self.value) if self.value in options else 0
        self.value = options[(i + direction) % len(options)]
        self.show()
        self.on_change(self.value)

    def roll(self):
        self.value = random.choice(list(self.options()))
        self.show()
        self.on_change(self.value)


# ---------------------------------------------------------------------------
# The small-number ElGamal used by "Learn ElGamal". Same formulas as
# key_generation.py, encryption.py and decryption.py, but any small prime works.
# ---------------------------------------------------------------------------
LEARN_PRIMES = (11, 13, 23, 29)


def prime_factors(n):
    factors, d = set(), 2
    while d * d <= n:
        while n % d == 0:
            factors.add(d)
            n //= d
        d += 1
    if n > 1:
        factors.add(n)
    return factors


def generators(p):
    """Starting numbers g whose powers visit every hour of the p-clock except 0."""
    factors = prime_factors(p - 1)
    return [g for g in range(2, p) if all(pow(g, (p - 1) // q, p) != 1 for q in factors)]


@dataclass
class LearnState:
    p: int = 23
    g: int = 5
    x: int = 6     # Bob's secret
    m: int = 9     # Alice's message
    k: int = 3     # Alice's random number

    def fix(self):
        gens = generators(self.p)
        if self.g not in gens:
            self.g = gens[0]
        self.x = min(max(self.x, 1), self.p - 2)
        self.k = min(max(self.k, 1), self.p - 2)
        self.m = min(max(self.m, 1), self.p - 1)

    @property
    def y(self):
        return pow(self.g, self.x, self.p)

    @property
    def c1(self):
        return pow(self.g, self.k, self.p)

    @property
    def mask(self):
        return pow(self.y, self.k, self.p)

    @property
    def c2(self):
        return self.m * self.mask % self.p

    @property
    def bob_mask(self):
        return pow(self.c1, self.x, self.p)

    @property
    def inverse(self):
        return pow(self.bob_mask, -1, self.p)

    @property
    def read(self):
        return self.c2 * self.inverse % self.p


def mod_line(base, exp, p):
    """'5^6 = 15,625, and 15,625 on a 23-hour clock is 8'."""
    full = base ** exp
    result = full % p
    if full < p:
        return f'{base}^{exp} = {full:,}, which is already on the {p}-hour clock'
    return (f'{base}^{exp} = {big(full)}. On a {p}-hour clock that is {result} '
            f'(take away {p} again and again)')


# ---------------------------------------------------------------------------
# Screens
# ---------------------------------------------------------------------------
class Screen(tk.Frame):
    """Base for every screen. later() timers stop when the screen closes."""

    def __init__(self, app):
        super().__init__(app, bg=BG)
        self.app = app
        self.engine = app.engine
        self._timers = set()
        self._toast = None

    def later(self, ms, callback):
        holder = []

        def run():
            self._timers.discard(holder[0])
            try:
                callback()
            except tk.TclError:
                pass            # a widget closed while we waited

        holder.append(self.after(ms, run))
        self._timers.add(holder[0])

    def destroy(self):
        for timer in list(self._timers):
            try:
                self.after_cancel(timer)
            except tk.TclError:
                pass
        self._timers.clear()
        super().destroy()

    def show_error(self, text):
        if self._toast is not None:
            self._toast.destroy()
        self._toast = tk.Label(self, text=text, font=FONT['bold'], fg='#FFFFFF', bg=TEXT,
                               padx=18, pady=10, wraplength=700, justify='left')
        self._toast.place(relx=0.5, rely=0.97, anchor='s')
        toast = self._toast
        self.later(5000, lambda: toast.destroy() if toast.winfo_exists() else None)

    def redraw(self):
        """Called after a zoom change."""


def header(screen, kicker, title, buttons=()):
    """Title on the left, small buttons on the right."""
    bar = tk.Frame(screen, bg=BG)
    bar.pack(fill='x', padx=28, pady=(18, 8))
    left = tk.Frame(bar, bg=BG)
    left.pack(side='left')
    if kicker:
        tk.Label(left, text=kicker, font=FONT['small_bold'], fg=PRIMARY, bg=BG).pack(anchor='w')
    title_label = tk.Label(left, text=title, font=FONT['h1'], fg=TEXT, bg=BG)
    title_label.pack(anchor='w')
    right = tk.Frame(bar, bg=BG)
    right.pack(side='right')
    made = []
    for text, command, color, solid in reversed(buttons):
        b = RoundButton(right, text, command, color, 'small', solid=solid)
        b.pack(side='right', padx=(8, 0))
        made.append(b)
    return bar, title_label, list(reversed(made))


class MenuScreen(Screen):
    def __init__(self, app):
        super().__init__(app)
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(expand=True, fill='x', pady=(0, 30))
        self.art = tk.Canvas(wrap, bg=BG, highlightthickness=0, height=int(380 * app.zoom))
        self.art.pack(fill='x')
        self.art.bind('<Configure>', lambda e: self.redraw())
        tk.Label(wrap, text='Alice sends Bob a secret message. You play Eve, the attacker '
                 'in the middle.', font=FONT['body'], fg=MUTED, bg=BG).pack(pady=(0, 24))
        row = tk.Frame(wrap, bg=BG)
        row.pack()
        RoundButton(row, 'Play the missions', app.show_map, EVE_C, 'big').pack(
            side='left', padx=10)
        RoundButton(row, 'Learn how ElGamal works', lambda: app.show_learn(0), ALICE_C,
                    'big').pack(side='left', padx=10)
        row = tk.Frame(wrap, bg=BG)
        row.pack(pady=(22, 0))
        self.teacher_btn = RoundButton(row, '', self.toggle_teacher, ORANGE, 'small')
        self.teacher_btn.pack(side='left', padx=6)
        RoundButton(row, 'Quit', app.destroy, GREY_BTN, 'small', solid=False).pack(
            side='left', padx=6)
        self._paint_teacher()
        if not ge.HAVE_HYBRID:
            tk.Label(wrap, text='The bonus mission needs one extra package: '
                     'python -m pip install cryptography', font=FONT['small'],
                     fg=ORANGE, bg=BG).pack(pady=(16, 0))
        tk.Label(self, text='F11 full screen   ·   Ctrl + / Ctrl − size   ·   '
                 'teacher mode: keys 1 to 5 jump to a mission', font=FONT['tiny'],
                 fg=MUTED, bg=BG).place(relx=0.5, rely=0.985, anchor='s')

    def redraw(self):
        c = self.art
        c.delete('all')
        z = self.app.zoom
        c.configure(height=int(380 * z))
        w = max(c.winfo_width(), 600)
        cx = w / 2
        c.create_text(cx, 50 * z, text='Operation ElGamal', font=FONT['title'], fill=TEXT)
        c.create_text(cx, 96 * z, text='An interactive lab on public-key encryption and the '
                      'discrete-log problem', font=FONT['h3'], fill=PRIMARY)
        ground = 335 * z
        ax, bx = cx - 270 * z, cx + 270 * z
        hand = ground - 6 - 64 * z
        c.create_line(ax + 70 * z, hand, bx - 70 * z, hand, width=3, capstyle='round',
                      fill=mix(PRIMARY, '#FFFFFF', 0.6))
        draw_envelope(c, cx - 140 * z, hand, 1.0 * z)
        draw_padlock(c, cx + 140 * z, hand + 4 * z, 1.0 * z, BOB_C)
        draw_person(c, ax, ground, ALICE, z, label='Alice · sender')
        draw_person(c, bx, ground, BOB, z, label='Bob · receiver')
        draw_person(c, cx, ground, EVE, z, label='Eve · you')

    def toggle_teacher(self):
        self.app.set_teacher(not self.app.teacher)
        self._paint_teacher()

    def _paint_teacher(self):
        on = self.app.teacher
        self.teacher_btn.set(text='Teacher mode: ON (all missions open)' if on
                             else 'Teacher mode: off', solid=on)


class MapScreen(Screen):
    """Choose a mission. Five cards; locked ones show a padlock."""

    def __init__(self, app):
        super().__init__(app)
        total = sum(stars_for(self.engine.record(n).points) for n in range(1, 6)
                    if self.engine.record(n))
        header(self, 'PLAY', 'Choose a mission', [
            ('Learn ElGamal', lambda: app.show_learn(0), ALICE_C, False),
            ('Menu', app.show_menu, GREY_BTN, False)])
        tk.Label(self, text=f'Stars collected: {total} of 15', font=FONT['h3'], fg=ORANGE,
                 bg=BG).pack(anchor='w', padx=24)
        self.row = tk.Frame(self, bg=BG)
        self.row.pack(fill='both', expand=True, padx=18, pady=16)
        self.cards = []
        for i, mission in enumerate(missions.ALL_MISSIONS):
            self.row.grid_columnconfigure(i, weight=1, uniform='cards')
            card = tk.Canvas(self.row, bg=BG, highlightthickness=0, width=10, height=10)
            card.grid(row=0, column=i, sticky='nsew', padx=6)
            card.bind('<Configure>', lambda e, c=card, m=mission: self.draw_card(c, m))
            self.cards.append((card, mission))
        self.row.grid_rowconfigure(0, weight=1)
        bottom = tk.Frame(self, bg=BG)
        bottom.pack(pady=(0, 22))
        RoundButton(bottom, 'See your results', app.show_results, ORANGE, 'normal').pack()

    def redraw(self):
        for card, mission in self.cards:
            self.draw_card(card, mission)

    def draw_card(self, c, mission):
        c.delete('all')
        w, avail = c.winfo_width(), c.winfo_height()
        if w < 50 or avail < 60:
            return
        z = min(self.app.zoom, avail / 330)           # shrink the card if space is short
        h = int(310 * z)
        n = mission.number
        unlocked, won = self.engine.is_unlocked(n), self.engine.is_won(n)
        color = MISSION_COLORS[n] if unlocked else FAINT
        round_rect(c, 2, 2, w - 2, h - 2, 14, fill=CARD,
                   outline=GOOD if won else LINE, width=1.5 if won else 1.2)
        r = 26 * z
        oval(c, w / 2 - r, 54 * z - r, w / 2 + r, 54 * z + r,
             fill=mix(color, '#FFFFFF', 0.86))
        c.create_text(w / 2, 54 * z, text='★' if mission.is_bonus else str(n), font=FONT['h2'],
                      fill=color if unlocked else MUTED)
        c.create_text(w / 2, 102 * z, text='BONUS' if mission.is_bonus else f'MISSION {n}',
                      font=FONT['small_bold'], fill=color if unlocked else MUTED)
        c.create_text(w / 2, 128 * z, text=KID_TITLES[n], font=FONT['h3'], fill=TEXT,
                      width=w - 24, justify='center')
        c.create_text(w / 2, 152 * z, text=KID_BLURBS[n], font=FONT['small'], fill=MUTED,
                      width=w - 30, justify='center', anchor='n')
        sy = h - 64 * z
        if not unlocked:
            draw_padlock(c, w / 2, sy, 0.9 * z, FAINT)
            c.create_text(w / 2, sy + 30 * z, text='Win the mission before' if n > 1 else '',
                          font=FONT['tiny'], fill=MUTED)
        else:
            got = stars_for(self.engine.record(n).points) if won else 0
            for i in range(3):
                draw_star(c, w / 2 + (i - 1) * 32 * z, sy, 12 * z,
                          SUN if i < got else '#EEF0F4', outline=SUN if i < got else FAINT)
            c.create_text(w / 2, sy + 32 * z, text='Play again  →' if won else 'Play  →',
                          font=FONT['button_small'], fill=color)
            c.configure(cursor='hand2')
            c.bind('<Button-1>', lambda e: self.app.play(n))
        c.move('all', 0, max(0, (avail - h) / 2 - 20))


class Stage(tk.Canvas):
    """The story stage: sky, Alice, Bob, Eve, a speech bubble and flying letters."""

    def __init__(self, master, screen):
        super().__init__(master, bg=CARD, highlightthickness=1, highlightbackground=LINE,
                         width=10, height=10)
        self.screen = screen
        self.moods = {ALICE: 'happy', BOB: 'happy', EVE: 'happy'}
        self.bubble = None            # (who, text, tone)
        self.counter = None           # (big text, small text, progress, colour)
        self.win = None               # (stars, lesson, buttons)
        self.flying = False
        self.bind('<Configure>', lambda e: self.redraw())

    # geometry ------------------------------------------------------------------
    def geo(self):
        w, h = max(self.winfo_width(), 300), max(self.winfo_height(), 200)
        s = max(0.55, min(1.3, h / 450))
        ground = h - 42
        return dict(w=w, h=h, s=s, ground=ground, ax=w * 0.13, bx=w * 0.87, ex=w * 0.5,
                    hand=ground - 6 - 64 * s, top=max(40, h * 0.28))

    def path_point(self, t):
        g = self.geo()
        # control point chosen so the curve's highest point is at g['top']
        p0, p1, p2 = (g['ax'] + 70 * g['s'], g['hand']), (g['ex'], 2 * g['top'] - g['hand']), \
            (g['bx'] - 70 * g['s'], g['hand'])
        return ((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])

    # drawing ---------------------------------------------------------------
    def redraw(self):
        self.delete('scene', 'bubble', 'counter', 'win')
        for child in self.winfo_children():
            child.destroy()
        g = self.geo()
        w, h, s, ground = g['w'], g['h'], g['s'], g['ground']
        pts = []
        for i in range(31):
            pts += self.path_point(i / 30)
        self.create_line(pts, fill=mix(PRIMARY, '#FFFFFF', 0.55), width=3, smooth=True,
                         capstyle='round', tags='scene')
        mid = self.path_point(0.5)
        self.create_text(mid[0], mid[1] - 14, text='public channel', font=FONT['tiny'],
                         fill=MUTED, tags='scene')
        eve_top = ground - 6 - 128 * s * 0.95
        self.create_line(g['ex'], eve_top - 6, mid[0], mid[1] + 8, width=2, dash=(6, 5),
                         fill=mix(EVE_C, '#FFFFFF', 0.45), tags='scene')
        eve_label = 'Eve · you' if not self.screen.engine.player_runs_setup else 'Eve'
        self.tops = {
            ALICE: draw_person(self, g['ax'], ground, ALICE, s, self.moods[ALICE], 'Alice'),
            BOB: draw_person(self, g['bx'], ground, BOB, s, self.moods[BOB], 'Bob'),
            EVE: draw_person(self, g['ex'], ground, EVE, s * 0.95, self.moods[EVE], eve_label),
        }
        self._draw_counter()
        self._draw_bubble()
        self._draw_win()
        self.tag_raise('letter')
        self.tag_raise('confetti')

    def _draw_bubble(self):
        self.delete('bubble')
        if not self.bubble or self.win:
            return
        who, text, tone = self.bubble
        g = self.geo()
        x = {ALICE: g['ax'], BOB: g['bx'], EVE: g['ex']}[who]
        side = {ALICE: 'right', BOB: 'left', EVE: 'up'}[who]
        tip_x = x + {ALICE: 20, BOB: -20, EVE: 0}[who] * g['s']
        max_w = g['w'] * (0.52 if who == EVE else 0.46)
        top = self.tops.get(who, g['hand'])
        if self.counter and who == EVE:
            top = min(top, g['h'] * 0.5)
        draw_bubble(self, text, tip_x, top - 6, side, max_w, ROLE_COLOR[who], tone)

    def _draw_counter(self):
        self.delete('counter')
        if not self.counter:
            return
        g = self.geo()
        main, sub, progress, color = self.counter
        cx, cy = g['ex'], g['h'] * 0.30
        bw = min(520, g['w'] * 0.5)
        round_rect(self, cx - bw / 2 - 22, cy - 56, cx + bw / 2 + 22, cy + 58, 14, fill=CARD,
                   outline=mix(color, '#FFFFFF', 0.4), width=1.5, tags='counter')
        self.create_text(cx, cy - 24, text=main, font=FONT['h2'], fill=color, tags='counter')
        round_rect(self, cx - bw / 2, cy + 4, cx + bw / 2, cy + 14, 5, fill='#EEF0F4',
                   tags='counter')
        if progress > 0:
            round_rect(self, cx - bw / 2, cy + 4, cx - bw / 2 + max(10, bw * progress),
                       cy + 14, 5, fill=color, tags='counter')
        self.create_text(cx, cy + 36, text=sub, font=FONT['small'], fill=MUTED,
                         tags='counter')

    def _draw_win(self):
        self.delete('win')
        if not self.win:
            return
        stars, title, lesson, buttons = self.win
        g = self.geo()
        cw = min(620, g['w'] * 0.7)
        cx, cy = g['w'] / 2, g['h'] * 0.45
        lesson_item = self.create_text(cx, 0, text=lesson, width=cw - 60, justify='center',
                                       font=FONT['body'], fill=TEXT, tags='win')
        x0, y0, x1, y1 = self.bbox(lesson_item)
        ch = 210 + (y1 - y0)
        top = max(10, cy - ch / 2)
        round_rect(self, cx - cw / 2, top, cx + cw / 2, top + ch, 18, fill=CARD,
                   outline=GOOD, width=1.5, tags='win')
        self.create_text(cx, top + 40, text=title, font=FONT['h1'], fill=GOOD, tags='win')
        for i in range(3):
            draw_star(self, cx + (i - 1) * 50, top + 92, 19, SUN if i < stars else '#EEF0F4',
                      outline=SUN if i < stars else FAINT, tags='win')
        self.coords(lesson_item, cx, top + 132)
        self.itemconfigure(lesson_item, anchor='n')
        self.tag_raise(lesson_item)
        row = tk.Frame(self, bg=CARD)
        for text, command, color, solid in buttons:
            RoundButton(row, text, command, color, 'normal', solid=solid).pack(
                side='left', padx=6)
        self.create_window(cx, top + ch - 46, window=row, tags='win')

    # changing what is shown -------------------------------------------------
    def say(self, who, text, mood=None, tone='normal'):
        if mood:
            self.moods[who] = mood
        self.bubble = (who, text, tone)
        self.redraw()

    def mood(self, who, mood):
        self.moods[who] = mood

    def set_counter(self, main, sub, progress, color=EVE_C):
        self.counter = (main, sub, progress, color)
        self._draw_counter()
        self.tag_raise('letter')

    def clear_counter(self):
        self.counter = None
        self.delete('counter')

    def show_win(self, stars, title, lesson, buttons):
        self.win = (stars, title, lesson, buttons)
        self.counter = None
        self.redraw()
        self.confetti()

    def fly(self, kind, on_done=None, copy_to_eve=True):
        """Animate a letter from Alice to Bob (or from Eve to Bob if kind == 'tamper')."""
        self.flying = True
        self.bubble = None
        self.redraw()
        frames = 56
        g = self.geo()
        eve_start = (g['ex'] + 52 * g['s'], g['ground'] - 110 * g['s'])
        copied = [False]

        def frame(i):
            self.delete('letter')
            t = i / frames
            t = t * t * (3 - 2 * t)
            if kind == 'tamper':
                mid = self.path_point(0.5)
                if t < 0.35:
                    f = t / 0.35
                    x = eve_start[0] + (mid[0] - eve_start[0]) * f
                    y = eve_start[1] + (mid[1] - eve_start[1]) * f
                else:
                    x, y = self.path_point(0.5 + (t - 0.35) / 0.65 * 0.5)
            else:
                x, y = self.path_point(t)
            draw_envelope(self, x, y, self.geo()['s'], kind)
            if copy_to_eve and kind != 'tamper' and t >= 0.5 and not copied[0]:
                copied[0] = True
                self.copy_to_eve(kind)
            if i < frames:
                self.screen.later(20, lambda: frame(i + 1))
            else:
                self.delete('letter')
                self.flying = False
                if on_done:
                    on_done()

        frame(0)

    def copy_to_eve(self, kind):
        start = self.path_point(0.5)
        g = self.geo()
        end = (g['ex'] + 52 * g['s'], g['ground'] - 120 * g['s'])
        steps = 22

        def frame(i):
            self.delete('copy')
            f = i / steps
            x = start[0] + (end[0] - start[0]) * f
            y = start[1] + (end[1] - start[1]) * f
            draw_envelope(self, x, y, g['s'] * 0.7, kind, tags='copy')
            if i < steps:
                self.screen.later(18, lambda: frame(i + 1))
            else:
                self.delete('copy')
                self.create_text(end[0] + 46 * g['s'], end[1] - 10, text='Copied!',
                                 font=FONT['h3'], fill=EVE_C, tags='copy')
                self.screen.later(900, lambda: self.delete('copy'))

        frame(0)

    def confetti(self):
        return                        # no confetti in the academic theme
        g = self.geo()
        colors = (ALICE_C, BOB_C, EVE_C, SUN, ORANGE, PINK)
        bits = [(random.uniform(0, g['w']), random.uniform(-g['h'] * 0.6, 0),
                 random.uniform(2, 6), random.choice(colors), random.uniform(-1.5, 1.5))
                for _ in range(90)]

        def frame(i):
            self.delete('confetti')
            if i > 70:
                return
            for x, y, speed, color, drift in bits:
                yy = y + speed * i * 3
                xx = x + drift * i
                if 0 <= yy <= g['h']:
                    self.create_rectangle(xx, yy, xx + 8, yy + 12, fill=color, outline='',
                                          tags='confetti')
            self.screen.later(30, lambda: frame(i + 1))

        frame(0)


class MissionScreen(Screen):
    """One mission as a short story: one bubble and one big action at a time."""

    PLAN = {
        1: ('bob_hello', 'alice_sends', 'eve_guess', 'eve_open'),
        2: ('bob_hello', 'alice_sends', 'eve_guess', 'eve_open'),
        3: ('bob_hello', 'alice_sends', 'eve_search'),
        4: ('bob_keys', 'alice_types', 'bob_opens', 'eve_estimate'),
        5: ('bob_keys', 'alice_long', 'bob_opens', 'eve_tamper', 'bob_rejects'),
    }

    def __init__(self, app):
        super().__init__(app)
        self.level = self.engine.level
        self.mission = self.level.mission
        self.n = self.mission.number
        self.group = self.level.group
        self.plan = self.PLAN[self.n]
        self.beat = -1
        self.search_run = None
        kicker = 'BONUS MISSION' if self.mission.is_bonus else f'MISSION {self.n} OF 4'
        _, _, made = header(self, kicker, KID_TITLES[self.n], [
            ('Hint', self.on_hint, SUN, True),
            ('Show me the math', self.toggle_math, ALICE_C, app.math_on),
            ('Start over', lambda: app.play(self.n), GREY_BTN, False),
            ('Missions', app.show_map, GREY_BTN, False)])
        self.hint_btn, self.math_btn = made[0], made[1]
        self.stars_lbl = tk.Label(self, font=FONT['h3'], fg=SUN, bg=BG)
        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=24)
        self.stage = Stage(body, self)
        self.stage.pack(side='left', fill='both', expand=True)
        self.drawer = tk.Frame(body, bg=CARD, highlightthickness=1, highlightbackground=LINE,
                               width=int(400 * app.zoom))
        self.drawer.pack_propagate(False)
        tk.Label(self.drawer, text='THE MATH', font=FONT['h3'], fg=ALICE_C,
                 bg=CARD).pack(anchor='w', padx=14, pady=(10, 0))
        self.math = InfoText(self.drawer)
        self.math.pack(fill='both', expand=True, padx=4, pady=(0, 6))
        if app.math_on:
            self.drawer.pack(side='right', fill='y', padx=(14, 0))
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=24, pady=(10, 16))
        self.hint_lbl = WrapLabel(bar, font=FONT['bold'], fg=TEXT, bg=HINT_BG, padx=14, pady=6,
                                  justify='center', anchor='center')
        self.actions_row = tk.Frame(bar, bg=BG)
        self.actions_row.pack()
        self.refresh()
        self.go(0)

    # helpers ---------------------------------------------------------------
    def go(self, beat):
        self.beat = beat
        self.hint_lbl.pack_forget()
        getattr(self, 'beat_' + self.plan[beat])()

    def next(self):
        if self.beat + 1 < len(self.plan):
            self.go(self.beat + 1)

    def say(self, who, text, mood='happy', tone='normal'):
        self.stage.say(who, text, mood, tone)

    def actions(self, *buttons, entry=None):
        """Replace the action row: (text, command, colour) tuples, big buttons."""
        for child in self.actions_row.winfo_children():
            child.destroy()
        self.entry = None
        if entry is not None:
            self.entry = tk.Entry(self.actions_row, font=FONT['body'], width=34, fg=TEXT,
                                  bg=CARD, relief='flat', highlightthickness=1,
                                  highlightbackground=LINE, highlightcolor=PRIMARY,
                                  insertbackground=TEXT)
            self.entry.insert(0, entry)
            self.entry.pack(side='left', padx=8, ipady=8)
        self.buttons = []
        if not buttons and self.level.won and not self.stage.win:
            buttons = (('Finish the mission ★', self.celebrate, GOOD),)
        for text, command, color in buttons:
            b = RoundButton(self.actions_row, text, command, color, 'big')
            b.pack(side='left', padx=8)
            self.buttons.append(b)

    def busy(self, on):
        for b in self.buttons:
            b.set(enabled=not on)

    def act(self, action, *args, speaker=None):
        """Run one engine action. Problems are said by a character, never raised."""
        if self.engine.level is not self.level:
            return None
        try:
            outcome = action(*args)
        except GameError as exc:
            self.say(speaker or EVE, f'Oops! {exc}', 'sad', 'oops')
            return None
        except Exception as exc:   # keep the demo alive whatever happens
            if ge.InvalidTag is not None and isinstance(exc, ge.InvalidTag):
                self.say(BOB, 'Someone changed this letter! The seal is broken.', 'sad', 'oops')
                return None
            traceback.print_exc()
            self.say(speaker or EVE, f'Oops, something went wrong: {exc}', 'sad', 'oops')
            return None
        self.refresh()
        return outcome

    def refresh(self):
        if self.engine.level is not self.level:
            return
        stars = stars_for(self.engine.potential_points) if not self.level.won \
            else stars_for(self.level.points)
        self.hint_btn.set(text=f'Hint ({self.level.hints_left} left)',
                          enabled=bool(self.level.hints_left) and not self.level.won)
        self.stars_lbl.configure(text='★' * stars)
        if self.app.math_on:
            self._refresh_math()

    def toggle_math(self):
        self.app.math_on = not self.app.math_on
        self.math_btn.set(solid=self.app.math_on)
        if self.app.math_on:
            self.drawer.configure(width=int(400 * self.app.zoom))
            self.drawer.pack(side='right', fill='y', padx=(14, 0))
            self._refresh_math()
        else:
            self.drawer.pack_forget()

    def on_hint(self):
        outcome = self.act(self.engine.use_hint)
        if outcome is None or not outcome.ok:
            return
        index = self.level.hints_used - 1
        hints = KID_HINTS.get(self.n, ())
        text = hints[index] if index < len(hints) else outcome.message
        self.hint_lbl.configure(text=f'Hint: {text}  (costs a star)')
        self.hint_lbl.pack(fill='x', pady=(0, 10), before=self.actions_row)

    # the math panel ---------------------------------------------------------------
    def _refresh_math(self):
        level, g = self.level, self.group
        view = self.engine.channel()
        parts = [(f'In the team guide this is {"the bonus" if self.mission.is_bonus else "Level " + str(self.n)}'
                  f' ({self.mission.title}).\n', 'muted'),
                 ('NUMBERS EVERYONE CAN SEE\n', 'head')]
        if g.toy:
            parts.append((f'clock size  p = {g.p:,}\nstarting no. g = {g.g}\n', None))
        else:
            parts.append((f'clock size  p = {short_number(g.p)}\n'
                          f'            ({g.p.bit_length():,} bits, RFC 7919)\n'
                          f'starting no. g = {g.g}\n', None))
        parts.append(('lock number y = g^x mod p = ' +
                      ('(not made yet)' if view.y is None else short_number(view.y)) + '\n',
                      'bob'))
        parts.append(("BOB'S SECRET\n", 'head'))
        if level.eve_x is not None:
            parts.append((f'x = {level.eve_x:,}   (Eve found it!)\n', 'eve'))
        else:
            parts.append(('x = ???   (never sent, only Bob has it)\n', 'bad'))
        ct = view.ciphertext
        parts.append(('THE LOCKED LETTER\n', 'head'))
        if ct is None:
            parts.append(('(nothing sent yet)\n', 'muted'))
        elif level.is_hybrid:
            parts += [('ElGamal part:  c1 = g^k = ' + short_number(ct.c1) + '\n', 'alice'),
                      ('Shared secret Z = y^k, HKDF turns Z into an AES key.\n', 'muted'),
                      ('AES-GCM part:  ', 'alice')]
            original = level.sent.ciphertext
            for i, byte in enumerate(ct.ciphertext[:8]):
                changed = view.tampered and byte != original[i]
                parts.append((f'{byte:02x}', 'bad' if changed else 'alice'))
            parts.append((f'… ({len(ct.ciphertext) - 16:,} bytes + 16-byte seal)\n', 'muted'))
            if view.tampered:
                parts.append(('Eve flipped the red byte.\n', 'bad'))
        else:
            parts.append(('c1 = g^k mod p,  c2 = m · y^k mod p\n', 'muted'))
            shown = 3 if g.toy else 1
            for c1, c2 in ct[:shown]:
                if g.toy:
                    parts.append((f'(c1, c2) = ({c1:,}, {c2:,})\n', 'alice'))
                else:
                    parts.append((f'c1 = {short_number(c1)}\nc2 = {short_number(c2)}\n',
                                  'alice'))
            if len(ct) > shown:
                parts.append((f'… {len(ct) - shown:,} more pairs ({len(ct):,} in all)\n',
                              'muted'))
        if level.search is not None:
            r = level.search
            speed = f'{rate_text(r.rate)} keys/s' if r.rate else 'too fast to measure'
            parts += [('BRUTE FORCE\n', 'head'),
                      (f'{r.attempts:,} keys tested in {ge.format_seconds(r.elapsed)} '
                       f'({speed})\n', None)]
        if level.estimate is not None:
            parts += [('BRUTE FORCE ESTIMATE\n', 'head'), (level.estimate.summary() + '\n', None)]
        notebook = self.engine.notebook(EVE)
        if notebook:
            parts.append(("EVE'S NOTEBOOK\n", 'head'))
            for o in notebook:
                parts += [('✓ ' if o.ok else '✗ ', 'good' if o.ok else 'bad'),
                          (o.message + '\n', None)]
        if level.hints_shown:
            parts.append(('HINTS (TEAM GUIDE WORDING)\n', 'head'))
            for hint in level.hints_shown:
                parts.append((f'• {hint}\n', 'game'))
        self.math.set(parts)

    # the story beats ------------------------------------------------------
    def beat_bob_hello(self):
        y, p = self.level.public_key.y, self.group.p
        text = {
            1: f"Hi, I'm Bob! I picked a secret number and used it to make my lock "
               f"number: {y}. Everyone can see {y}. My secret number stays with me!",
            2: f'I made my numbers bigger! My clock now has {p} hours and my lock number '
               f'is {y}. That means 465 possible secret numbers!',
            3: f'Now my clock has {p:,} hours, and my secret is brand-new and random. '
               f'That makes 65,061 possible secrets, and no clues this time!',
        }[self.n]
        self.say(BOB, text)
        self.actions(('Next ▶', self.next, BOB_C))

    def beat_alice_sends(self):
        self.say(ALICE, "I'm Alice! I wrote Bob a secret message. I'll lock it with Bob's "
                        'lock number and send it.')
        self.actions(('Send it ▶', self._send_auto, ALICE_C))

    def _send_auto(self):
        self.busy(True)
        self.stage.fly('normal', self.next)

    def beat_eve_guess(self):
        if self.n == 1:
            text = ("Psst! I'm Eve the spy, and that's you! I copied the locked letter. "
                    "To open it I need Bob's secret number. It's one of these. Test one!")
        else:
            text = ('465 secrets is a lot to test by hand! I picked four likely ones. '
                    'Test them. Stuck? Press Hint to read a note I found.')
        self.say(EVE, text)
        self.actions(*[(f'Try {c}', lambda c=c: self._guess(c), EVE_C)
                       for c in self.mission.candidates])

    def _guess(self, c):
        outcome = self.act(self.engine.eve_check_key, c)
        if outcome is None:
            return
        result, y = outcome.value, self.level.public_key.y
        if outcome.ok:
            self.go(self.plan.index('eve_open'))
            return
        for b in self.buttons:
            if b.text == f'Try {c}':
                b.set(text=f'{c} ✗', enabled=False)
        self.say(EVE, f'Nope! {c} makes the lock number {result.computed_y}, not {y}. '
                      'Try another one!', 'sad', 'oops')

    def beat_eve_open(self):
        x, y = self.level.eve_x, self.level.public_key.y
        self.say(EVE, f"Yes! {x} makes the lock number {y}. So Bob's secret number is {x}. "
                      'Now I can open the letter!', 'happy', 'good')
        self.actions(('Open the letter ▶', self._eve_open, EVE_C))

    def _eve_open(self):
        outcome = self.act(self.engine.eve_decrypt)
        if outcome is not None and outcome.ok:
            self.stage.mood(ALICE, 'surprised')
            self.stage.mood(BOB, 'surprised')
            self.say(EVE, f'I opened it! It says:\n"{outcome.value}"', 'happy', 'good')
            self.actions()

    def beat_eve_search(self):
        self.say(EVE, '65,061 numbers is way too many to test by hand. But my computer '
                      'can test them all, one after another!')
        self.actions(('Let the computer try ▶', self._search, EVE_C))

    def _search(self):
        try:
            self.search_run = self.engine.start_search(chunk=SEARCH_CHUNK)
        except GameError as exc:
            self.say(EVE, f'Oops! {exc}', 'sad', 'oops')
            return
        self.busy(True)
        self.stage.bubble = None
        self.stage.mood(EVE, 'surprised')
        self.stage.redraw()
        self._tick()

    def _tick(self):
        run = self.search_run
        result = run.step()
        if run.cancelled:
            return
        total = self.group.order - 1
        self.stage.set_counter(f'Testing number {result.attempts:,}',
                               f'of {total:,} possible secrets', result.attempts / total)
        if not run.done:
            self.later(SEARCH_DELAY_MS, self._tick)
            return
        self.refresh()
        found = self.act(self.engine.eve_decrypt)
        self.stage.clear_counter()
        text = found.value if found is not None else '?'
        self.stage.mood(EVE, 'happy')
        self.say(EVE, f"Found it! Bob's secret is {result.x:,}. My computer tested "
                      f'{result.attempts:,} numbers in just {ge.format_seconds(result.elapsed)}.'
                      f'\nThe letter says: "{text}"', 'happy', 'good')
        self.actions()

    def beat_bob_keys(self):
        if self.n == 4:
            text = ('Time for giant, real-size numbers! Press the button to make my keys.')
        else:
            text = ('Bonus mission: the super lock! It mixes ElGamal with AES, a very fast '
                    'lock for long letters. First, I need fresh keys.')
        self.say(BOB, text)
        self.actions(("Make Bob's keys ▶", self._keys, BOB_C))

    def _keys(self):
        outcome = self.act(self.engine.generate_keys, speaker=BOB)
        if outcome is None:
            return
        digits = len(str(self.level.public_key.y))
        self.say(BOB, f'Done! My lock number is now {digits} digits long. That is giant! '
                      '(Press "Show me the math" to see it.)', 'happy', 'good')
        self.actions(('Next ▶', self.next, BOB_C))

    def beat_alice_types(self):
        self.say(ALICE, "Write a secret message for Bob. I'll lock it with his giant lock "
                        'and send it!')
        self.actions(('Lock & send ▶', self._send_typed, ALICE_C),
                     entry=self.mission.secret_message)

    def _send_typed(self):
        outcome = self.act(self.engine.alice_encrypt, self.entry.get(), speaker=ALICE)
        if outcome is not None:
            self.busy(True)
            self.stage.fly('normal', self.next)

    def beat_alice_long(self):
        self.say(ALICE, f"This time I'm sending a long letter: {len(LONG_LETTER):,} "
                        'characters! The super lock handles that easily.')
        self.actions(('Lock & send the letter ▶', self._send_long, ALICE_C))

    def _send_long(self):
        outcome = self.act(self.engine.alice_encrypt, LONG_LETTER, speaker=ALICE)
        if outcome is not None:
            self.busy(True)
            self.stage.fly('super', self.next)

    def beat_bob_opens(self):
        self.say(BOB, "A letter for me! I'll open it with my secret number.")
        self.actions(('Bob opens it ▶', self._bob_open, BOB_C))

    def _bob_open(self):
        outcome = self.act(self.engine.bob_decrypt, speaker=BOB)
        if outcome is None:
            return
        text = outcome.value or ''
        first = text.split('\n')[0]
        if len(first) > 60:
            first = first[:60] + '…'
        self.say(BOB, f'I can read it:\n"{first}"', 'happy', 'good')
        self.actions(('Next ▶', self.next, BOB_C))

    def beat_eve_estimate(self):
        self.say(EVE, 'Can my computer test every secret number, like in Computer Power?')
        self.actions(('Let the computer try ▶', self._estimate, EVE_C))

    def _estimate(self):
        outcome = self.act(self.engine.show_estimate)
        if outcome is None:
            return
        est = outcome.value
        self.say(EVE, f'No way! There are about {keys_text(est)} secret numbers. Even '
                      f'testing a trillion every second would take {est.duration_text()}. '
                      'The universe is only about 14 billion years old!', 'surprised', 'oops')
        self.actions()

    def beat_eve_tamper(self):
        self.say(EVE, "I can't open the super lock... but I can sneak in and change one "
                      'letter while it travels. Hehe!')
        self.actions(('Change one letter ▶', self._tamper, EVE_C))

    def _tamper(self):
        outcome = self.act(self.engine.tamper, 0)
        if outcome is not None:
            self.busy(True)
            self.stage.fly('tamper', self.next)

    def beat_bob_rejects(self):
        self.say(BOB, 'Another letter for me? Let me open it.')
        self.actions(('Bob opens it ▶', self._bob_reject, BOB_C))

    def _bob_reject(self):
        outcome = self.act(self.engine.bob_decrypt, speaker=BOB)
        if outcome is None:
            return
        if outcome.ok:          # not tampered (should not happen in this story)
            self.say(BOB, f'I can read it: "{outcome.value[:60]}"', 'happy', 'good')
            self.actions()
            return
        self.stage.mood(EVE, 'sad')
        self.say(BOB, 'Someone changed this letter! The seal is broken, so I will not '
                      'trust it. Nice try, Eve!', 'sad', 'oops')
        self.actions()

    # winning ------------------------------------------------------------------
    def celebrate(self):
        if self.engine.level is not self.level or self.stage.win:
            return
        upcoming = missions.next_mission(self.mission)
        buttons = []
        if upcoming is not None and not (upcoming.is_bonus and not ge.HAVE_HYBRID) \
                and self.engine.is_unlocked(upcoming.number):
            label = 'Bonus mission ▶' if upcoming.is_bonus else 'Next mission ▶'
            buttons.append((label, lambda: self.app.play(upcoming.number), GOOD, True))
        else:
            buttons.append(('See your results ▶', self.app.show_results, GOOD, True))
        buttons.append(('Missions', self.app.show_map, GREY_BTN, False))
        self.stage.show_win(stars_for(self.level.points), 'Mission complete!',
                            KID_LESSONS[self.n], buttons)
        self.actions()

    def redraw(self):
        self.stage.redraw()
        for b in self.buttons:
            b.redraw()


class ResultsScreen(Screen):
    """Stars per mission, a key size vs. time chart and what Eve learned."""

    def __init__(self, app):
        super().__init__(app)
        engine = self.engine
        self.measured = engine.measured_rate is not None
        self.rate = engine.measured_rate or attacker.DEFAULT_GUESSES_PER_SECOND
        self.rows = engine.summary(self.rate)
        stars = sum(stars_for(engine.record(n).points) for n in range(1, 6) if engine.record(n))
        header(self, 'YOUR RESULTS', f'You collected {stars} of 15 stars!', [
            ('Missions', app.show_map, GREY_BTN, False),
            ('Play again', app.restart, EVE_C, False),
            ('Menu', app.show_menu, GREY_BTN, False)])
        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=24, pady=(6, 18))
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=3, uniform='r')
        body.grid_columnconfigure(1, weight=2, uniform='r')
        left = tk.Frame(body, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 14))
        tk.Label(left, text='How long would Eve need to try every secret?', font=FONT['h3'],
                 fg=TEXT, bg=CARD).pack(anchor='w', padx=18, pady=(14, 0))
        speed = (f'At {rate_text(self.rate)} tries per second, the speed of this computer '
                 'in Computer Power.' if self.measured else
                 f'At {rate_text(self.rate)} tries per second, much faster than a laptop.')
        WrapLabel(left, text=speed + ' The time line is a log scale: each step is much, '
                  'much longer than the last.', font=FONT['small'], fg=MUTED,
                  bg=CARD).pack(fill='x', padx=18)
        self.chart = tk.Canvas(left, bg=CARD, highlightthickness=0, width=10, height=10)
        self.chart.pack(fill='both', expand=True, padx=8, pady=8)
        self.chart.bind('<Configure>', lambda e: self.draw_chart())
        right = tk.Frame(body, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        right.grid(row=0, column=1, sticky='nsew')
        tk.Label(right, text='What Eve learned', font=FONT['h3'], fg=TEXT,
                 bg=CARD).pack(anchor='w', padx=18, pady=(14, 6))
        for n, (title, text) in enumerate(TAKEAWAYS, start=1):
            row = tk.Frame(right, bg=CARD)
            row.pack(fill='x', padx=18, pady=(0, 10))
            record = engine.record(n)
            got = stars_for(record.points) if record else 0
            stars = tk.Canvas(row, bg=CARD, highlightthickness=0, width=78, height=26)
            stars.pack(side='left', anchor='n', padx=(0, 8))
            for i in range(3):
                draw_star(stars, 13 + i * 25, 13, 11, SUN if i < got else '#F3F4F6',
                          outline=SUN if i < got else FAINT)
            col = tk.Frame(row, bg=CARD)
            col.pack(side='left', fill='x', expand=True)
            tk.Label(col, text=title, font=FONT['small_bold'], fg=TEXT, bg=CARD).pack(anchor='w')
            WrapLabel(col, text=text, font=FONT['small'], fg=MUTED, bg=CARD).pack(fill='x')

    def redraw(self):
        self.draw_chart()

    def draw_chart(self):
        c = self.chart
        c.delete('all')
        width, height = c.winfo_width(), c.winfo_height()
        if width < 200 or height < 140:
            return
        rows = self.rows[:4]
        values = [r.estimate.log10_seconds for r in rows]
        left, right, top, bottom = 170, 20, 30, 34
        x0, x1 = left, width - right
        lo = min(-1, math.floor(min(values[:3])) - 1)
        hi = LOG_AGE_OF_UNIVERSE + 2.5

        def sx(v):
            return x0 + (min(max(v, lo), hi) - lo) / (hi - lo) * (x1 - x0)

        ticks = ((-9, '1 ns'), (-6, '1 µs'), (-3, '1 ms'), (0, '1 s'),
                 (math.log10(3600), '1 hour'), (math.log10(YEAR_SECONDS), '1 year'),
                 (math.log10(1e6 * YEAR_SECONDS), '1 million years'))
        for v, text in ticks:
            if lo <= v <= hi:
                c.create_line(sx(v), top, sx(v), height - bottom, fill='#EEF0F4')
                c.create_text(sx(v), height - bottom + 8, text=text, anchor='n',
                              font=FONT['tiny'], fill=MUTED)
        xa = sx(LOG_AGE_OF_UNIVERSE)
        c.create_line(xa, top - 8, xa, height - bottom, fill=ORANGE, dash=(5, 4), width=2)
        c.create_text(xa - 4, top - 10, text='age of the universe', anchor='se',
                      font=FONT['tiny'], fill=ORANGE)
        band = (height - top - bottom) / len(rows)
        thick = min(26, band * 0.45)
        for i, (r, v) in enumerate(zip(rows, values)):
            yc = top + band * (i + 0.5)
            c.create_text(x0 - 12, yc - 9, text=KID_TITLES[r.number], anchor='e',
                          font=FONT['small_bold'], fill=TEXT)
            c.create_text(x0 - 12, yc + 10, text=f'{r.bits:,}-bit clock', anchor='e',
                          font=FONT['tiny'], fill=MUTED)
            broken = v > hi
            end = x1 if broken else max(sx(v), x0 + 8)
            round_rect(c, x0, yc - thick / 2, end, yc + thick / 2, min(6, thick / 2),
                       fill=BAD if broken else PRIMARY)
            label = nice_duration(v)
            if broken:
                for dx in (-36, -27):
                    c.create_line(x1 + dx, yc + thick / 2 + 3, x1 + dx + 9,
                                  yc - thick / 2 - 3, fill=CARD, width=5)
                text = c.create_text(x1, yc - thick / 2 - 6, anchor='se', fill=TEXT,
                                     font=FONT['small_bold'], text=f'{label}! (bar cut off)')
                bx0, by0, bx1, by1 = c.bbox(text)
                c.tag_lower(c.create_rectangle(bx0 - 4, by0, bx1 + 2, by1, fill=CARD,
                                               outline=''), text)
            else:
                c.create_text(end + 8, yc, anchor='w', font=FONT['small'], fill=TEXT,
                              text=label)


class LearnScreen(Screen):
    """Learn ElGamal: seven short pages with numbers you can change."""

    PAGES = (
        ('idea', 'The big idea', BOB),
        ('clock', 'Clock math', ALICE),
        ('keys', 'Bob makes his keys', BOB),
        ('lock', 'Alice locks a message', ALICE),
        ('unlock', 'Bob unlocks it', BOB),
        ('eve', 'Can Eve break it?', EVE),
        ('hybrid', 'Hybrid ElGamal: the super lock', ALICE),
    )

    def __init__(self, app, page=0):
        super().__init__(app)
        self.s = app.learn
        self.page = max(0, min(page, len(self.PAGES) - 1))
        name, title, who = self.PAGES[self.page]
        self.who, self.text = who, ''
        _, self.title_lbl, _ = header(
            self, f'LEARN ELGAMAL · STEP {self.page + 1} OF {len(self.PAGES)}', title, [
                ('Play the missions', app.show_map, EVE_C, False),
                ('Menu', app.show_menu, GREY_BTN, False)])
        dots = tk.Canvas(self, bg=BG, highlightthickness=0, height=16, width=48 * len(self.PAGES),
                         cursor='hand2')
        dots.pack(anchor='w', padx=28)
        for i in range(len(self.PAGES)):          # progress bar, one segment per page
            fill = PRIMARY if i <= self.page else '#DDE1EA'
            item = round_rect(dots, i * 48, 5, i * 48 + 42, 11, 3, fill=fill)
            dots.tag_bind(item, '<Button-1>', lambda e, i=i: app.show_learn(i))
        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=24, pady=(6, 0))
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=2, uniform='learn')
        body.grid_columnconfigure(1, weight=3, uniform='learn')
        self.teacher = tk.Canvas(body, bg=BG, highlightthickness=0, width=10, height=10)
        self.teacher.grid(row=0, column=0, sticky='nsew', padx=(0, 14))
        self.teacher.bind('<Configure>', lambda e: self.draw_teacher())
        self.play = tk.Frame(body, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        self.play.grid(row=0, column=1, sticky='nsew')
        self.inner = tk.Frame(self.play, bg=CARD)
        self.inner.pack(fill='both', expand=True, padx=20, pady=16)
        nav = tk.Frame(self, bg=BG)
        nav.pack(fill='x', padx=24, pady=(12, 16))
        if self.page > 0:
            RoundButton(nav, '◀ Back', lambda: app.show_learn(self.page - 1), GREY_BTN,
                        'normal', solid=False).pack(side='left')
        if self.page + 1 < len(self.PAGES):
            RoundButton(nav, 'Next ▶', lambda: app.show_learn(self.page + 1), ROLE_COLOR[who],
                        'big').pack(side='right')
        else:
            RoundButton(nav, 'Play the missions ▶', app.show_map, EVE_C, 'big').pack(side='right')
        self.refresh = lambda: None
        getattr(self, 'page_' + name)(self.inner)
        self.refresh()

    # teacher with a speech bubble -------------------------------------------
    def say(self, text):
        self.text = text
        self.draw_teacher()

    def draw_teacher(self):
        c = self.teacher
        c.delete('all')
        w, h = c.winfo_width(), c.winfo_height()
        if w < 100 or h < 150:
            return
        s = max(0.6, min(1.3, h / 470))
        ground = h - 40
        x = w * 0.3
        top = draw_person(c, x, ground, self.who, s, 'happy',
                          {ALICE: 'Alice', BOB: 'Bob', EVE: 'Eve'}[self.who], tags='t')
        if self.text:
            draw_bubble(c, self.text, x + 16 * s, top - 6, 'right', w - 20,
                        ROLE_COLOR[self.who], 'normal', tags='t')

    def redraw(self):
        self.draw_teacher()
        self.refresh()

    # building blocks for the playground ---------------------------------------
    def heading(self, parent, text, color=MUTED):
        tk.Label(parent, text=text, font=FONT['small_bold'], fg=color,
                 bg=parent.cget('bg')).pack(anchor='w', pady=(10, 2))

    def steps_box(self, parent):
        box = tk.Frame(parent, bg=CARD)
        box.pack(fill='x', pady=(6, 0))
        return box

    def fill_steps(self, box, rows):
        """rows: (number, words, formula, colour). Rebuilt each time numbers change."""
        for child in box.winfo_children():
            child.destroy()
        for number, words, formula, color in rows:
            row = tk.Frame(box, bg=CARD)
            row.pack(fill='x', pady=4)
            tag = tk.Canvas(row, width=34, height=34, bg=CARD, highlightthickness=0)
            tag.pack(side='left', anchor='n')
            oval(tag, 2, 2, 32, 32, fill=color)
            tag.create_text(17, 17, text=str(number), font=FONT['button_small'],
                            fill=ink_on(color))
            col = tk.Frame(row, bg=CARD)
            col.pack(side='left', fill='x', expand=True, padx=(10, 0))
            WrapLabel(col, text=words, font=FONT['body'], fg=TEXT, bg=CARD).pack(fill='x')
            if formula:
                WrapLabel(col, text=formula, font=FONT['mono'], fg=color, bg=CARD).pack(fill='x')

    def big_cards(self, parent, cards):
        """Side-by-side coloured cards: (title, lines, colour)."""
        row = tk.Frame(parent, bg=CARD)
        row.pack(fill='x', pady=(12, 0))
        for i, (title, lines, color) in enumerate(cards):
            row.grid_columnconfigure(i, weight=1, uniform='bc')
            card = tk.Frame(row, bg=mix(color, '#FFFFFF', 0.93), highlightthickness=1,
                            highlightbackground=mix(color, '#FFFFFF', 0.5))
            card.grid(row=0, column=i, sticky='nsew', padx=(0 if i == 0 else 10, 0))
            tk.Label(card, text=title, font=FONT['small_bold'], fg=color,
                     bg=card.cget('bg')).pack(anchor='w', padx=12, pady=(8, 0))
            tk.Label(card, text=lines, font=FONT['mono_big'], fg=TEXT, bg=card.cget('bg'),
                     justify='left').pack(anchor='w', padx=12, pady=(0, 10))
        return row

    def p_chooser(self, parent, on_change):
        self.heading(parent, 'CLOCK SIZE p (A PRIME NUMBER)')
        row = tk.Frame(parent, bg=CARD)
        row.pack(anchor='w')
        chips = []

        def choose(p):
            self.s.p = p
            self.s.fix()
            for chip, value in chips:
                chip.set(solid=(value == p))
            on_change()

        for p in LEARN_PRIMES:
            chip = RoundButton(row, str(p), lambda p=p: choose(p), ALICE_C, 'small',
                               solid=(p == self.s.p))
            chip.pack(side='left', padx=(0, 8))
            chips.append((chip, p))

    # page 1 ---------------------------------------------------------------------
    def page_idea(self, box):
        self.say("ElGamal lets you send secret messages. I make two keys: a public lock that "
                 'I give to everyone, and a secret key that only I keep. Anyone can lock a '
                 'message with my lock. Only my secret key opens it!')
        art = tk.Canvas(box, bg=CARD, highlightthickness=0, height=420, width=10)
        art.pack(fill='both', expand=True)

        def draw(event=None):
            art.delete('all')
            w = art.winfo_width()
            if w < 100:
                return
            h = art.winfo_height()
            s = max(0.6, min(1.0, h / 440))
            cx = w / 2
            draw_padlock(art, cx - w * 0.22, 70 * s, 2.0 * s, BOB_C, open_=True)
            art.create_text(cx - w * 0.22, 130 * s, text="Bob's PUBLIC lock (y)",
                            font=FONT['h3'], fill=BOB_C)
            art.create_text(cx - w * 0.22, 158 * s, text='He gives copies to everyone',
                            font=FONT['small'], fill=MUTED)
            draw_key(art, cx + w * 0.22 - 26 * s, 60 * s, 1.3 * s, ORANGE)
            art.create_text(cx + w * 0.22, 130 * s, text="Bob's SECRET key (x)",
                            font=FONT['h3'], fill=ORANGE)
            art.create_text(cx + w * 0.22, 158 * s, text='He never shows it to anyone',
                            font=FONT['small'], fill=MUTED)
            ground = h - 50
            for x, who, words in ((cx - w * 0.33, ALICE, 'locks messages'),
                                  (cx, EVE, 'sees what is sent,\nnever the secret key'),
                                  (cx + w * 0.33, BOB, 'opens them')):
                draw_person(art, x, ground - 30 * s, who, 0.75 * s, 'happy', tags='a')
                art.create_text(x, ground, text=f'{ROLE_NAME[who]} {words}', anchor='n',
                                font=FONT['small_bold'], fill=ROLE_COLOR[who],
                                justify='center')

        art.bind('<Configure>', draw)

    # page 2 ---------------------------------------------------------------------
    def page_clock(self, box):
        self.presses = 1
        left = tk.Frame(box, bg=CARD)
        left.pack(side='left', fill='y')
        right = tk.Frame(box, bg=CARD)
        right.pack(side='left', fill='both', expand=True, padx=(18, 0))

        def changed():
            self.presses = 1
            self.g_step.set_options(self.s.g, values=generators(self.s.p))
            self.refresh()

        self.p_chooser(left, changed)
        self.g_step = Stepper(left, 'STARTING NUMBER g', self.s.g, 0, 0,
                              lambda v: (setattr(self.s, 'g', v), changed()), ALICE_C,
                              values=generators(self.s.p))
        self.g_step.pack(anchor='w', pady=(10, 0))
        row = tk.Frame(left, bg=CARD)
        row.pack(anchor='w', pady=(16, 0))
        self.times_btn = RoundButton(row, '', self._press, ALICE_C, 'big')
        self.times_btn.pack(side='left')
        RoundButton(row, 'Start again', lambda: (setattr(self, 'presses', 1), self.refresh()),
                    GREY_BTN, 'small', solid=False).pack(side='left', padx=10)
        self.clock_note = WrapLabel(left, font=FONT['body'], fg=TEXT, bg=CARD, wraplength=330)
        self.clock_note.pack(fill='x', pady=(14, 0))
        self.clock = tk.Canvas(right, bg=CARD, highlightthickness=0, width=10, height=10)
        self.clock.pack(fill='both', expand=True)
        self.clock.bind('<Configure>', lambda e: self._draw_clock())

        def refresh():
            s = self.s
            self.times_btn.set(text=f'× {s.g}')
            value = pow(s.g, self.presses, s.p)
            previous = pow(s.g, self.presses - 1, s.p)
            product = previous * s.g
            step = (f'{previous} × {s.g} = {product}' +
                    (f', and {product} on a {s.p}-hour clock is {value}.'
                     if product >= s.p else '.'))
            times = ' × '.join([str(s.g)] * self.presses) if self.presses <= 4 else \
                f'{s.g} × {s.g} × … × {s.g}'
            self.clock_note.configure(
                text=f'The hand shows {s.g}^{self.presses} = {value}.\n'
                     f'({s.g}^{self.presses} means {times}, {self.presses} '
                     f'time{"s" if self.presses != 1 else ""}, on the clock.)\n'
                     f'Last step: {step}')
            self.say(f'ElGamal does its math on a clock. On a {s.p}-hour clock, after '
                     f'{s.p - 1} comes 0 again, so {s.p + 2} o\'clock is really 2 o\'clock. '
                     f'Press × {s.g} to keep multiplying by {s.g}. The hand jumps all over! '
                     'Going forward is easy. Going backwards ("how many presses reach '
                     'this number?") is hard. That is what keeps Bob\'s secret safe.')
            self._draw_clock()

        self.refresh = refresh

    def _press(self):
        self.presses = self.presses % (self.s.p - 1) + 1
        self.refresh()

    def _draw_clock(self):
        c = self.clock
        c.delete('all')
        w, h = c.winfo_width(), c.winfo_height()
        if w < 120 or h < 120:
            return
        s = self.s
        r = min(w, h) / 2 - 30
        cx, cy = w / 2, h / 2
        oval(c, cx - r - 18, cy - r - 18, cx + r + 18, cy + r + 18,
             fill=mix(PRIMARY, '#FFFFFF', 0.95), outline=mix(PRIMARY, '#FFFFFF', 0.45), width=2)
        visited = [pow(s.g, e, s.p) for e in range(1, self.presses + 1)]
        current = visited[-1]
        for v in range(s.p):
            angle = math.pi / 2 - 2 * math.pi * v / s.p
            x, y = cx + r * math.cos(angle), cy - r * math.sin(angle)
            if v == current:
                oval(c, x - 17, y - 17, x + 17, y + 17, fill=PRIMARY)
            elif v in visited:
                oval(c, x - 14, y - 14, x + 14, y + 14, fill=mix(PRIMARY, '#FFFFFF', 0.8))
            c.create_text(x, y, text=str(v), font=FONT['small_bold'],
                          fill='#FFFFFF' if v == current else TEXT)
        angle = math.pi / 2 - 2 * math.pi * current / s.p
        c.create_line(cx, cy, cx + (r - 26) * math.cos(angle), cy - (r - 26) * math.sin(angle),
                      fill=PRIMARY, width=4, arrow='last', arrowshape=(14, 16, 6),
                      capstyle='round')
        oval(c, cx - 7, cy - 7, cx + 7, cy + 7, fill=PRIMARY)

    # page 3 ---------------------------------------------------------------------
    def page_keys(self, box):
        self.p_chooser(box, lambda: (self.x_step.set_options(self.s.x, 1, self.s.p - 2),
                                     self.refresh()))
        self.x_step = Stepper(box, "BOB'S SECRET NUMBER x", self.s.x, 1, self.s.p - 2,
                              lambda v: (setattr(self.s, 'x', v), self.refresh()), BOB_C,
                              dice=True)
        self.x_step.pack(anchor='w', pady=(10, 0))
        steps = self.steps_box(box)
        cards = tk.Frame(box, bg=CARD)
        cards.pack(fill='x')

        def refresh():
            s = self.s
            self.say(f'First I pick a secret number x. Then I multiply g = {s.g} by itself '
                     f'x times on the clock. Where I land is my public lock number y. I share '
                     f'p, g and y with everyone. I never share x!')
            self.fill_steps(steps, [
                (1, f'Bob picks a secret number: x = {s.x}', '', BOB_C),
                (2, 'He works out his lock number  y = g^x mod p', mod_line(s.g, s.x, s.p),
                 BOB_C),
                (3, f'Bob\'s lock number is y = {s.y}', '', BOB_C)])
            for child in cards.winfo_children():
                child.destroy()
            self.big_cards(cards, [
                ('PUBLIC: EVERYONE SEES', f'p = {s.p}\ng = {s.g}\ny = {s.y}', ALICE_C),
                ('SECRET: ONLY BOB', f'x = {s.x}', ORANGE)])

        self.refresh = refresh

    # page 4 ---------------------------------------------------------------------
    def page_lock(self, box):
        row = tk.Frame(box, bg=CARD)
        row.pack(fill='x')
        self.m_step = Stepper(row, "ALICE'S MESSAGE m (A NUMBER)", self.s.m, 1, self.s.p - 1,
                              lambda v: (setattr(self.s, 'm', v), self.refresh()), ALICE_C)
        self.m_step.pack(side='left')
        self.k_step = Stepper(row, 'RANDOM NUMBER k', self.s.k, 1, self.s.p - 2,
                              lambda v: (setattr(self.s, 'k', v), self.refresh()), PINK,
                              dice=True)
        self.k_step.pack(side='left', padx=(30, 0))
        steps = self.steps_box(box)
        cards = tk.Frame(box, bg=CARD)
        cards.pack(fill='x')

        def refresh():
            s = self.s
            self.say(f'My message has to be a number, like {s.m} for "meet at {s.m}". I pick '
                     f'a random number k just for this message. I send two numbers: c1 is a '
                     f'clue for Bob, and c2 is my message hidden under a mask. Bob\'s lock '
                     f'is y = {s.y} (p = {s.p}, g = {s.g}).')
            self.fill_steps(steps, [
                (1, 'Make the clue  c1 = g^k mod p', mod_line(s.g, s.k, s.p), PINK),
                (2, 'Make the mask from Bob\'s lock  mask = y^k mod p',
                 mod_line(s.y, s.k, s.p), PINK),
                (3, 'Hide the message under the mask  c2 = m × mask mod p',
                 f'{s.m} × {s.mask} = {s.m * s.mask}, and on the {s.p}-hour clock that is '
                 f'{s.c2}', ALICE_C)])
            for child in cards.winfo_children():
                child.destroy()
            self.big_cards(cards, [('ALICE SENDS (c1, c2)', f'({s.c1}, {s.c2})', ALICE_C),
                                   ('SHE KEEPS SECRET', f'k = {s.k}', PINK)])

        self.refresh = refresh

    # page 5 ---------------------------------------------------------------------
    def page_unlock(self, box):
        steps = self.steps_box(box)
        cards = tk.Frame(box, bg=CARD)
        cards.pack(fill='x')
        why = WrapLabel(box, font=FONT['small'], fg=MUTED, bg=CARD)
        why.pack(fill='x', pady=(14, 0))

        def refresh():
            s = self.s
            self.say(f'I get (c1, c2) = ({s.c1}, {s.c2}). I use my secret x = {s.x} on the '
                     'clue c1 and get the very same mask Alice used, without ever learning '
                     'her k! Then I undo the mask and read the message.')
            self.fill_steps(steps, [
                (1, 'Make the mask from the clue  mask = c1^x mod p',
                 mod_line(s.c1, s.x, s.p) + f'. Same mask as Alice: {s.mask}!', BOB_C),
                (2, f'Find the "undo" number: which number times {s.bob_mask} gives 1 '
                    'on the clock?',
                 f'{s.bob_mask} × {s.inverse} = {s.bob_mask * s.inverse}, and on the '
                 f'{s.p}-hour clock that is 1. So undo = {s.inverse}', BOB_C),
                (3, 'Undo the mask  m = c2 × undo mod p',
                 f'{s.c2} × {s.inverse} = {s.c2 * s.inverse}, and on the {s.p}-hour clock '
                 f'that is {s.read}', BOB_C)])
            for child in cards.winfo_children():
                child.destroy()
            ok = s.read == s.m
            self.big_cards(cards, [('BOB READS', f'm = {s.read}', BOB_C),
                                   ('ALICE SENT', f'm = {s.m}  {"✓" if ok else "✗"}',
                                    ALICE_C)])
            why.configure(text='Why do both get the same mask? Alice makes y^k = (g^x)^k. '
                               'Bob makes c1^x = (g^k)^x. Both are g multiplied by itself '
                               'x × k times. Change the numbers on the earlier pages and '
                               'it still works!')

        self.refresh = refresh

    # page 6 ---------------------------------------------------------------------
    def page_eve(self, box):
        sees = tk.Frame(box, bg=CARD)
        sees.pack(fill='x')
        RoundButton(box, 'Let Eve test every x ▶', self._eve_try, EVE_C, 'big').pack(
            anchor='w', pady=(14, 6))
        self.tries = InfoText(box, height=4, font='mono')
        self.tries.configure(bg=CARD)
        self.tries.pack(fill='x')
        self.eve_result = WrapLabel(box, font=FONT['bold'], fg=EVE_C, bg=CARD)
        self.eve_result.pack(fill='x', pady=(6, 0))
        est = attacker.estimate(FFDHE3072)
        compare = tk.Frame(box, bg=CARD)
        compare.pack(fill='x', pady=(10, 0))

        def refresh():
            s = self.s
            self.say(f'I see everything that is sent: p = {s.p}, g = {s.g}, y = {s.y}, '
                     f'c1 = {s.c1} and c2 = {s.c2}. I never see x. To find it, I test '
                     f'x = 1, 2, 3, … until {s.g}^x lands on {s.y}. With small numbers that '
                     'is quick. With real numbers it is hopeless!')
            for child in sees.winfo_children():
                child.destroy()
            self.big_cards(sees, [('EVE SEES', f'p={s.p} g={s.g} y={s.y}\n'
                                               f'c1={s.c1} c2={s.c2}', EVE_C),
                                  ('EVE NEVER SEES', 'x   k', BAD)])
            self.tries.set([('Press the button to watch Eve try.', 'muted')])
            self.eve_result.configure(text='')
            for child in compare.winfo_children():
                child.destroy()
            self.big_cards(compare, [
                (f'THIS CLOCK ({s.p} HOURS)', f'{s.p - 2} secrets\ninstant', BOB_C),
                ('REAL ELGAMAL (3,072 BITS)', f'{keys_text(est)} secrets\n'
                                              f'{est.duration_text()}', BAD)])

        self.refresh = refresh

    def _eve_try(self):
        s = self.s
        parts = []

        def step(x):
            value = pow(s.g, x, s.p)
            hit = value == s.y
            parts.append((f'x={x}→{value}' + (' ✓  ' if hit else '  '), 'good' if hit else None))
            self.tries.set(parts, scroll_end=True)
            if hit:
                m = s.c2 * pow(pow(s.c1, x, s.p), -1, s.p) % s.p
                self.eve_result.configure(
                    text=f'Eve found x = {x} after {x} tries and reads the message: m = {m}.')
            elif x < s.p - 2:
                self.later(140, lambda: step(x + 1))

        self.tries.set([])
        step(1)

    # page 7 ---------------------------------------------------------------------
    def page_hybrid(self, box):
        self.say('Locking a long letter number by number is slow. So the super lock uses '
                 'ElGamal just once, to share a secret. HKDF turns that secret into a key for '
                 'AES, a super-fast lock. AES-GCM also adds a seal, so Bob can tell if '
                 'anyone changed even one letter.')
        art = tk.Canvas(box, bg=CARD, highlightthickness=0, height=150, width=10)
        art.pack(fill='x')

        def draw(event=None):
            art.delete('all')
            w = art.winfo_width()
            if w < 200:
                return
            bw = (w - 60) / 3
            boxes = (('1. ElGamal', 'shares a secret Z\n(the slow part, once)', BOB_C),
                     ('2. HKDF', 'turns Z into a\n256-bit AES key', ORANGE),
                     ('3. AES-GCM', 'locks the letter fast\nand adds a seal', ALICE_C))
            for i, (title, words, color) in enumerate(boxes):
                x0 = i * (bw + 30)
                round_rect(art, x0, 10, x0 + bw, 140, 20, fill=mix(color, '#FFFFFF', 0.85),
                           outline=color, width=3)
                art.create_text(x0 + bw / 2, 44, text=title, font=FONT['h3'], fill=color)
                art.create_text(x0 + bw / 2, 96, text=words, font=FONT['small'], fill=TEXT,
                                justify='center')
                if i < 2:
                    art.create_line(x0 + bw + 4, 75, x0 + bw + 26, 75, fill=TEXT, width=3,
                                    arrow='last')

        art.bind('<Configure>', draw)
        self.heading(box, 'TRY THE SUPER LOCK (REAL 3,072-BIT KEYS)', ALICE_C)
        row = tk.Frame(box, bg=CARD)
        row.pack(anchor='w')
        enabled = ge.HAVE_HYBRID
        RoundButton(row, 'Lock a letter', self._h_lock, ALICE_C, 'small', enabled=enabled).pack(
            side='left')
        RoundButton(row, 'Change one letter', self._h_tamper, EVE_C, 'small',
                    enabled=enabled).pack(side='left', padx=8)
        RoundButton(row, 'Bob opens it', self._h_open, BOB_C, 'small', enabled=enabled).pack(
            side='left')
        self.h_status = WrapLabel(box, font=FONT['bold'], fg=MUTED, bg=CARD,
                                  text='Press "Lock a letter" to start.' if enabled else
                                  'Install the cryptography package to try this: '
                                  'python -m pip install cryptography')
        self.h_status.pack(fill='x', pady=(8, 0))
        self.heading(box, 'PLAIN ELGAMAL HAS NO SEAL', BAD)
        RoundButton(box, 'Eve changes plain ElGamal', self._h_plain, BAD, 'small').pack(
            anchor='w')
        self.plain_status = WrapLabel(box, font=FONT['body'], fg=MUTED, bg=CARD)
        self.plain_status.pack(fill='x', pady=(6, 0))
        self.h_keys = self.h_packet = self.h_sent = None

    def _h_lock(self):
        from hybrid_encryption import hybrid_encrypt
        if self.h_keys is None:
            self.h_keys = generate_keys(FFDHE3072)
        self.h_sent = self.h_packet = hybrid_encrypt(LONG_LETTER, self.h_keys[0])
        self.h_status.configure(fg=ALICE_C, text=f'Alice locked a {len(LONG_LETTER):,}-'
                                f'character letter: one ElGamal step, then AES. '
                                f'{len(self.h_packet.ciphertext):,} bytes are on their way.')

    def _h_tamper(self):
        if self.h_sent is None:
            self.h_status.configure(fg=ORANGE, text='Lock a letter first.')
            return
        self.h_packet = attacker.tamper_packet(self.h_sent, 0)
        self.h_status.configure(fg=EVE_C, text='Eve flipped one bit of the first byte. '
                                'The letter looks almost the same...')

    def _h_open(self):
        from hybrid_decryption import hybrid_decrypt_text
        if self.h_packet is None:
            self.h_status.configure(fg=ORANGE, text='Lock a letter first.')
            return
        try:
            text = hybrid_decrypt_text(self.h_packet, self.h_keys[1])
        except ge.InvalidTag:
            self.h_status.configure(fg=BAD, text='Authentication failed! The seal is broken, '
                                    'so Bob knows someone changed the letter.')
            return
        self.h_status.configure(fg=GOOD, text=f'Bob read it: "{text[:48]}…" The seal is fine.')

    def _h_plain(self):
        s = self.s
        changed_c2 = s.c2 * 2 % s.p
        reads = changed_c2 * s.inverse % s.p
        self.plain_status.configure(
            fg=TEXT, text=f'With your numbers, Alice sends (c1, c2) = ({s.c1}, {s.c2}) for '
                          f'm = {s.m}. Eve doubles c2 and sends ({s.c1}, {changed_c2}). Bob '
                          f'reads m = {reads} and gets no warning at all!')


# ---------------------------------------------------------------------------
# The application window
# ---------------------------------------------------------------------------
class App(tk.Tk):
    def __init__(self, teacher=False, zoom=None):
        super().__init__()
        self.title('Operation ElGamal')
        self.configure(bg=BG)
        self.fonts = Fonts(self)
        self._build_topbar()
        self.teacher = False
        self.math_on = False
        self.learn = LearnState()
        self.screen = None
        self.engine = GameEngine()
        self.set_teacher(teacher)
        self._place_window(zoom)
        self.report_callback_exception = self._callback_error
        self.bind('<F11>', lambda e: self.attributes(
            '-fullscreen', not self.attributes('-fullscreen')))
        self.bind('<Escape>', lambda e: self.attributes('-fullscreen', False))
        for mod in ('Control', 'Command'):
            try:
                self.bind(f'<{mod}-equal>', lambda e: self.set_zoom(self.zoom + 0.1))
                self.bind(f'<{mod}-plus>', lambda e: self.set_zoom(self.zoom + 0.1))
                self.bind(f'<{mod}-minus>', lambda e: self.set_zoom(self.zoom - 0.1))
                self.bind(f'<{mod}-0>', lambda e: self.set_zoom(1.0))
            except tk.TclError:
                pass                     # Command only exists on macOS
        self.bind('<Key>', self._on_key)

    def _build_topbar(self):
        """Dark navigation bar across the top of every screen."""
        bar = tk.Frame(self, bg=HEADER)
        bar.pack(side='top', fill='x')
        tk.Label(bar, text='ElGamal Lab', font=FONT['h3'], fg='#FFFFFF', bg=HEADER).pack(
            side='left', padx=(26, 12), pady=11)
        tk.Label(bar, text='EECE 455  ·  Cryptography and Network Security',
                 font=FONT['small'], fg=HEADER_TEXT, bg=HEADER).pack(side='left')
        self.nav = {}
        items = (('menu', 'Home', self.show_menu), ('learn', 'Learn', lambda: self.show_learn(0)),
                 ('map', 'Missions', self.show_map), ('results', 'Results', self.show_results))
        for key, text, command in reversed(items):
            item = tk.Label(bar, text=text, font=FONT['small_bold'], fg=HEADER_TEXT, bg=HEADER,
                            padx=16, cursor='hand2')
            item.pack(side='right', fill='y')
            item.bind('<Button-1>', lambda e, c=command: c())
            self.nav[key] = item
        self.teacher_tag = tk.Label(bar, text='Teacher mode', font=FONT['tiny'], fg=TEXT,
                                    bg='#FCD34D', padx=8, pady=2)

    def _paint_topbar(self, key=None):
        if key is not None:
            for name, item in self.nav.items():
                on = name == key
                item.configure(fg='#FFFFFF' if on else HEADER_TEXT,
                               bg='#312E81' if on else HEADER)
        if self.teacher:
            self.teacher_tag.pack(side='right', padx=(0, 12))
        else:
            self.teacher_tag.pack_forget()

    def _place_window(self, zoom):
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(1440, sw - 40), min(880, sh - 80)
        self.geometry(f'{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 20)}')
        self.minsize(min(1000, w), min(620, h))
        self.zoom = 1.0
        if zoom is None:          # fit the screen; Ctrl + / Ctrl - change it later
            if w >= 1300 and h >= 800:
                zoom = 1.0
            elif w >= 1200 and h >= 700:
                zoom = 0.88
            else:
                zoom = 0.78
        self.set_zoom(zoom)

    def set_zoom(self, factor):
        self.zoom = round(min(1.8, max(0.6, factor)), 2)
        self.fonts.zoom(self.zoom)
        stack = [self]
        while stack:
            widget = stack.pop()
            if isinstance(widget, RoundButton):
                widget.redraw()
            stack.extend(widget.winfo_children())
        if self.screen is not None:
            self.screen.redraw()

    def set_teacher(self, on):
        """Teacher mode unlocks every mission. Turning it off starts a new game."""
        if on:
            self.engine.unlock_all()
        elif self.teacher:
            self.engine.reset_game()
        self.teacher = on
        self._paint_topbar()

    def _on_key(self, event):
        if not self.teacher or isinstance(event.widget, (tk.Entry, tk.Text)):
            return
        if event.char in ('1', '2', '3', '4', '5') and not (event.state & 0x4):
            self.play(int(event.char))

    def _callback_error(self, exc, value, tb):
        traceback.print_exception(exc, value, tb)
        if self.screen is not None:
            self.screen.show_error(f'Something went wrong: {value}')

    # -- screens ------------------------------------------------------------
    def show(self, screen_class, *args):
        old, self.screen = self.screen, None
        if old is not None:
            old.destroy()
        self.screen = screen_class(self, *args)
        self.screen.pack(fill='both', expand=True)
        self._paint_topbar({'MenuScreen': 'menu', 'LearnScreen': 'learn', 'MapScreen': 'map',
                            'MissionScreen': 'map', 'ResultsScreen': 'results'}.get(
                                screen_class.__name__))

    def show_menu(self):
        self.show(MenuScreen)

    def show_map(self):
        self.show(MapScreen)

    def show_results(self):
        self.show(ResultsScreen)

    def show_learn(self, page=0):
        self.show(LearnScreen, page)

    def play(self, number):
        """Start (or replay) a mission and show it."""
        try:
            self.engine.start_level(number)
        except GameError as exc:
            if self.screen is None:
                self.show_map()
            self.screen.show_error(str(exc))
            return
        self.show(MissionScreen)

    def restart(self):
        self.engine.reset_game()
        if self.teacher:
            self.engine.unlock_all()
        self.show_map()


def main(argv=None):
    parser = argparse.ArgumentParser(description='Operation ElGamal, the game.')
    parser.add_argument('--teacher', '--presenter', action='store_true', dest='teacher',
                        help='unlock every mission (rehearsals and the live demo)')
    parser.add_argument('--level', type=int, choices=range(1, 6), metavar='N',
                        help='open straight on mission N (5 = bonus); turns on teacher mode')
    parser.add_argument('--learn', action='store_true', help='open the Learn ElGamal lessons')
    parser.add_argument('--zoom', type=float, default=None,
                        help='size, e.g. 1.2 for a projector (default: fit the screen)')
    args = parser.parse_args(argv)
    app = App(teacher=args.teacher or args.level is not None, zoom=args.zoom)
    if args.level:
        app.play(args.level)
    elif args.learn:
        app.show_learn(0)
    else:
        app.show_menu()
    app.mainloop()


if __name__ == '__main__':
    main()
