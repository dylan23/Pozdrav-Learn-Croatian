"""Pozdrav! - learn croatian travel phrases with sinclair"""
import ctypes
import glob
import json
import math
import os
import random
import sys
import tkinter as tk
import tkinter.font as tkfont
import unicodedata
from tkinter import messagebox, ttk

import threading

import learning
from scenarios import SCENARIOS
from sinclair import Brain
from words import CATEGORIES, PRONUNCIATION_TIPS, REVIEW_FLAGS, WORDS

APP_NAME = "Pozdrav! Croatian Travel Words"
SESSION_SIZE = 10
ALT_KEYS = {"c": "č", "v": "ć", "d": "đ", "s": "š", "z": "ž"}
STATUS_LABEL = {"new": "new", "learning": "learning", "familiar": "getting there", "mastered": "mastered"}

BG = "#000000"
CARD = "#070707"
CARD2 = "#121212"
LINE = "#3a3208"
YEL = "#ffd400"
YEL_DIM = "#8a7300"
TEXT = "#ece8e1"
MUTED = "#a39f96"
RED = "#e5323f"
WHITE = "#f4f1ea"
GREEN = "#3ddc84"

HEAD = "Cinzel"
HEADX = "Cinzel Black"
BODY = "EB Garamond"
SYM = "Segoe UI Symbol"

CATEGORY_TIPS = {
    "Greetings & Basics": "Use 'Bok' with friends and young people, 'Dobar dan' with everyone else.",
    "Food & Drink": "Waiters won't bring the bill until you ask — say 'Račun, molim!'",
    "Directions & Places": "Every coastal town has a 'Stari grad' (old town). That's where the good stuff is.",
    "Transport": "Ferries ('trajekt') fill up in summer — buy your 'karta' early!",
    "Accommodation": "Lots of places are private 'apartmani' — look for the blue 'Sobe / Rooms' signs.",
    "Shopping & Money": "Croatia uses the euro. Small bakeries and markets often want 'gotovina' (cash).",
    "Numbers": "Numbers are your best friend at the market. Practise them out loud!",
    "Time & Days": "Shops can close early on 'nedjelja' (Sunday) — plan ahead.",
    "Emergencies & Health": "The emergency number in Croatia is 112. Hopefully you never need it!",
    "Questions & Needs": "Start with 'Imate li...?' or 'Trebam...' and point — you'll be understood.",
    "Beach & Nature": "Many Croatian beaches are pebbly: 'šljunak'. Water shoes help with 'ježinci' (urchins).",
    "People & Describing": "Use 'gospodin' / 'gospođa' to be polite with older people.",
    "Useful Verbs": "'Plaćam!' at the end of a meal means 'It's on me!'",
}
CORRECT = ["Točno! Bravo!", "Odlično! You're a natural.", "Super! Keep it going.", "Tako je! That's it.",
           "Bravo! The locals will love you.", "Savršeno! Perfect."]
WRONG = ["Ajme... not quite. It's '{hr}' = {en}.", "Nema veze — no worries! '{hr}' means {en}.",
         "Close one! Remember: '{hr}' [{pron}].", "Polako... '{hr}' is {en}. You'll get it next time."]
CLICK_LINES = [
    "Oi! Stop poking me and learn some words.",
    "Sinclair's rule #1: always say 'Dobar dan' when you walk into a shop.",
    "In Croatian you'd say 'Ja sam Sinclair' — I am Sinclair. Now you try with your name!",
    "Fun fact: Croatia has over 1,000 islands.",
    "Fun fact: the necktie was invented in Croatia — 'kravata'!",
    "Say 'Živjeli!' when you clink glasses. Look people in the eye!",
    "Tip: '{hr}' [{pron}] means {en}.",
    "Croatian is spelled exactly how it sounds. No surprises, unlike English!",
    "Ajmo! (Let's go!) Pick a mode and get practising.",
]


def resource(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def load_fonts():
    for path in glob.glob(resource(os.path.join("fonts", "*.ttf"))):
        try:
            ctypes.windll.gdi32.AddFontResourceExW(path, 0x10, 0)
        except (AttributeError, OSError):
            pass


def data_file():
    folder = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "CroatianTravelWords")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "progress.json")


def strip_accents(s):
    s = s.replace("đ", "dj").replace("Đ", "Dj")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def normalize(s, accents=True):
    s = s.lower().replace("...", " ")
    for ch in "?!.,;:¿¡\"'":
        s = s.replace(ch, " ")
    s = " ".join(s.split())
    return s if accents else strip_accents(s)


def mix(a, b, t):
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(pa, pb))


def fmt_day(d, today):
    delta = (d - today).days
    if delta == 0:
        return "today"
    if delta == 1:
        return "tomorrow"
    return d.strftime("%a %d %b")


class Btn(tk.Canvas):

    def __init__(self, parent, text, cmd, solid=False, size=12, width=None, pady=9, color=YEL,
                 font=None, upper=True, radius=9):
        self.font = tkfont.Font(family=font or HEAD, size=size, weight="bold")
        self.text = text.upper() if upper else text
        self.upper = upper
        w = (self.font.measure("0") * width if width else self.font.measure(self.text)) + 40
        h = self.font.metrics("linespace") + 2 * pady
        super().__init__(parent, width=w, height=h, bg=parent["bg"], highlightthickness=0, cursor="hand2")
        self.cmd, self.solid, self.color, self.enabled, self.radius = cmd, solid, color, True, radius
        self.hot = False
        self.bind("<Configure>", lambda e: self.paint())
        self.bind("<Enter>", lambda e: self.hover(True))
        self.bind("<Leave>", lambda e: self.hover(False))
        self.bind("<Button-1>", lambda e: self.click())
        self.paint()

    def hover(self, hot):
        self.hot = hot
        self.paint()

    def paint(self, fill=None, fg=None, outline=None):
        self.delete("all")
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        if self.winfo_width() > 1:
            w, h = self.winfo_width(), self.winfo_height()
        if fill is None:
            filled = self.enabled and (self.solid != self.hot)
            fill = self.color if filled else BG
            fg = BG if filled else self.color
            outline = self.color
        rounded(self, 2, 2, w - 2, h - 2, self.radius, fill=fill, outline=outline, width=2)
        self.create_text(w / 2, h / 2, text=self.text, fill=fg, font=self.font)

    def click(self):
        if self.enabled and self.cmd:
            self.cmd()

    def set(self, text=None, solid=None, color=None):
        if text is not None:
            self.text = text.upper() if self.upper else text
        if solid is not None:
            self.solid = solid
        if color is not None:
            self.color = color
        self.paint()

    def result(self, color):
        self.enabled = False
        self.config(cursor="arrow")
        self.paint = lambda *a, **k: Btn.paint(self, color or BG, BG if color else "#5d5a54", color or "#2a2a2a")
        self.paint()


def label(parent, text="", size=13, color=TEXT, bold=False, bg=None, font=None, **kw):
    fam = font or BODY
    style = "bold" if bold else "normal"
    return tk.Label(parent, text=text, font=(fam, size, style), fg=color, bg=bg or parent["bg"], **kw)


def caps(parent, text, size=10, color=YEL, bg=None, **kw):
    return label(parent, text.upper(), size, color, True, bg, HEAD, **kw)


def bar(parent, fraction, color=YEL, width=260, height=6):
    c = tk.Canvas(parent, width=width, height=height, bg=parent["bg"], highlightthickness=0)
    r = height / 2
    c.create_line(r, r, width - r, r, fill="#1c1a12", width=height, capstyle="round")
    if fraction > 0:
        c.create_line(r, r, max(r + 0.1, (width - r) * fraction), r, fill=color, width=height, capstyle="round")
    return c


def checker(parent, cols, rows, size, bg=None):
    c = tk.Canvas(parent, width=cols * size, height=rows * size, bg=bg or parent["bg"], highlightthickness=0)
    for r in range(rows):
        for k in range(cols):
            c.create_rectangle(k * size, r * size, (k + 1) * size, (r + 1) * size,
                               fill=RED if (r + k) % 2 == 0 else WHITE, outline="")
    return c


def hazard(canvas, width, height, step=18):
    canvas.delete("all")
    canvas.create_rectangle(0, 0, width, height, fill=BG, outline="")
    for x in range(-height, width + height, step * 2):
        canvas.create_polygon(x, height, x + step, height, x + step + height, 0, x + height, 0, fill=YEL, outline="")


def rounded(canvas, x1, y1, x2, y2, r, **kw):
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = []
    for cx, cy, start in ((x2 - r, y1 + r, -90), (x2 - r, y2 - r, 0), (x1 + r, y2 - r, 90), (x1 + r, y1 + r, 180)):
        for k in range(9):
            a = math.radians(start + k * 90 / 8)
            pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
    return canvas.create_polygon(pts, **kw)


class RoundPanel(tk.Canvas):

    def __init__(self, parent, fill=CARD, border=LINE, bw=1, radius=14, pad=None, auto=False):
        super().__init__(parent, bg=parent["bg"], highlightthickness=0, height=10)
        self.fill, self.border, self.bw, self.radius, self.auto = fill, border, bw, radius, auto
        self.pad = pad if pad is not None else int(radius * 0.35) + bw + 1
        self.inner = tk.Frame(self, bg=fill)
        self.win = self.create_window(self.pad, self.pad, window=self.inner, anchor="nw")
        self.bind("<Configure>", self._layout)
        if auto:
            self.inner.bind("<Configure>", lambda e: self.config(height=self.inner.winfo_reqheight() + 2 * self.pad))

    def _layout(self, e=None):
        w, h = self.winfo_width(), self.winfo_height()
        self.delete("shape")
        rounded(self, self.bw / 2, self.bw / 2, w - self.bw / 2 - 1, h - self.bw / 2 - 1, self.radius,
                fill=self.fill, outline=self.border, width=self.bw, tags="shape")
        self.tag_lower("shape")
        self.itemconfig(self.win, width=max(1, w - 2 * self.pad))
        if not self.auto:
            self.itemconfig(self.win, height=max(1, h - 2 * self.pad))

    def recolor(self, fill=None, border=None):
        if fill:
            self.fill = fill
            self.inner.config(bg=fill)
        if border:
            self.border = border
        self._layout()


def panel(parent, **pack):
    pack = pack or {"fill": "both", "expand": True}
    p = RoundPanel(parent, auto=not pack.get("expand"))
    p.pack(**pack)
    return p.inner


def rounded_entry(parent, **kw):
    box = RoundPanel(parent, fill=BG, border=YEL_DIM, bw=2, radius=10, auto=True)
    e = tk.Entry(box.inner, relief="flat", bd=0, bg=BG, fg=YEL, insertbackground=YEL, highlightthickness=0,
                 readonlybackground=BG, **kw)
    e.pack(fill="x", padx=8, pady=4)
    e.bind("<FocusIn>", lambda ev: box.recolor(border=YEL), add="+")
    e.bind("<FocusOut>", lambda ev: box.recolor(border=YEL_DIM), add="+")
    return box, e


class Mascot(tk.Canvas):

    def __init__(self, parent, on_click):
        super().__init__(parent, bg=BG, highlightthickness=0, width=320)
        self.img_closed = tk.PhotoImage(file=resource("mascot.png"))
        self.img_talk = tk.PhotoImage(file=resource("mascot_talk.png"))
        self.text = ""
        self.shown = 0
        self.job = None
        self.mouth_open = False
        self.glow = 0.0
        self.ash = [self._new_ash(random.random()) for _ in range(38)]
        self.bind("<Configure>", lambda e: self.draw())
        self.tag_bind("face", "<Button-1>", lambda e: on_click())
        self.after(50, self.drift)

    def _new_ash(self, y=None):
        return {"x": random.random(), "y": 1.05 if y is None else y, "v": random.uniform(0.0015, 0.005),
                "r": random.uniform(1, 2.6), "p": random.uniform(0, 6.28), "c": random.choice((YEL, "#ff9d00", RED, MUTED))}

    def drift(self):
        w, h = self.winfo_width(), self.winfo_height()
        self.glow += 0.06
        for i, a in enumerate(self.ash):
            a["y"] -= a["v"]
            a["p"] += 0.05
            if a["y"] < -0.05:
                self.ash[i] = a = self._new_ash()
            x = a["x"] * w + math.sin(a["p"]) * 8
            y = a["y"] * h
            self.coords(f"ash{i}", x - a["r"], y - a["r"], x + a["r"], y + a["r"])
        self.itemconfig("halo", outline=mix(BG, YEL, 0.18 + 0.12 * math.sin(self.glow)))
        self.after(50, self.drift)

    def say(self, text):
        if self.job:
            self.after_cancel(self.job)
        self.text = text
        self.shown = 0
        self.tick()

    def tick(self):
        self.shown = min(len(self.text), self.shown + 3)
        talking = self.shown < len(self.text)
        self.mouth_open = talking and (self.shown // 4) % 2 == 0
        self.draw()
        self.job = self.after(28, self.tick) if talking else None

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 50:
            return
        for i, a in enumerate(self.ash):
            x, y = a["x"] * w, a["y"] * h
            self.create_oval(x, y, x + a["r"] * 2, y + a["r"] * 2, fill=a["c"], outline="", tags=f"ash{i}")

        face_h = self.img_closed.height()
        face_top = h - face_h - 62
        cx = w // 2
        for k, rad in enumerate((150, 138)):
            self.create_oval(cx - rad, face_top + face_h / 2 - rad, cx + rad, face_top + face_h / 2 + rad,
                             outline=mix(BG, YEL, 0.25 if k else 0.12), width=2, tags="halo" if k else "")
        img = self.img_talk if self.mouth_open else self.img_closed
        self.create_image(cx, face_top + (-2 if self.mouth_open else 0), image=img, anchor="n", tags="face")
        self.create_text(cx, h - 44, text="SINCLAIR", fill=YEL, font=(HEADX, 18))
        self.create_text(cx, h - 20, text="tvoj vodič  ·  your guide  ·  click me", fill=MUTED, font=(BODY, 11, "italic"))

        if not self.text:
            return
        pad, bx1, bx2 = 18, 16, w - 16
        tw = bx2 - bx1 - 2 * pad
        probe = self.create_text(0, 0, text=self.text, width=tw, font=(BODY, 14), anchor="nw")
        _, ty1, _, ty2 = self.bbox(probe)
        self.delete(probe)
        by2 = face_top - 14
        by1 = max(10, by2 - (ty2 - ty1) - 2 * pad - 22)
        rounded(self, bx1 - 4, by1 - 4, bx2 + 4, by2 + 4, 16, fill=mix(BG, YEL, 0.12), outline="")
        tail = (cx - 26, by2 - 2, cx + 10, by2 - 2, cx - 4, by2 + 26)
        self.create_polygon(tail, fill=YEL, outline=YEL, width=2)
        rounded(self, bx1, by1, bx2, by2, 12, fill=BG, outline=YEL, width=2)
        self.create_polygon(cx - 21, by2 - 3, cx + 6, by2 - 3, cx - 4, by2 + 16, fill=BG, outline="")
        self.create_text(bx1 + pad, by1 + 12, text="SINCLAIR SAYS", fill=YEL, font=(HEAD, 9, "bold"), anchor="nw")
        self.create_text(bx1 + pad, by1 + 32, text=self.text[:self.shown], width=tw,
                         font=(BODY, 14), fill=TEXT, anchor="nw")


class App(tk.Tk):
    def __init__(self):
        load_fonts()
        super().__init__()
        global HEAD, HEADX, BODY
        fams = set(tkfont.families(self))
        if "Cinzel" not in fams:
            HEAD = HEADX = "Georgia"
        if "Cinzel Black" not in fams:
            HEADX = HEAD
        if "EB Garamond" not in fams:
            BODY = "Georgia"
        self.title(APP_NAME)
        self.geometry("1260x820")
        self.minsize(1100, 740)
        self.configure(bg=BG)
        try:
            self.iconbitmap(default=resource("logo.ico"))
        except tk.TclError:
            pass
        self.store = learning.Store(data_file())
        self.sched = learning.Scheduler(self.store)
        self.session = None
        self.category = tk.StringVar(value="All categories")
        self.flip_first = tk.BooleanVar(value=False)
        self._keys = []
        self._style()
        self._header()
        main = tk.Frame(self, bg=BG)
        main.pack(fill="both", expand=True)
        side = tk.Frame(main, bg=BG, width=330)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.brain = Brain(self)
        self._chat_panel(side)
        self.mascot = Mascot(side, self.poke)
        self.mascot.pack(fill="both", expand=True, padx=(5, 0))
        tk.Frame(main, bg=LINE, width=1).pack(side="left", fill="y", pady=20)
        self.body = tk.Frame(main, bg=BG)
        self.body.pack(side="left", fill="both", expand=True, padx=28, pady=22)
        self.show_home()

    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Treeview", font=(BODY, 13), rowheight=32, background=CARD, fieldbackground=CARD,
                    foreground=TEXT, bordercolor=LINE, borderwidth=0)
        s.map("Treeview", background=[("selected", YEL)], foreground=[("selected", BG)])
        s.configure("Treeview.Heading", font=(HEAD, 10, "bold"), background=BG, foreground=YEL,
                    relief="flat", bordercolor=LINE, padding=6)
        s.map("Treeview.Heading", background=[("active", CARD2)])
        s.configure("TCombobox", fieldbackground=BG, background=BG, foreground=YEL, arrowcolor=YEL,
                    bordercolor=YEL, lightcolor=BG, darkcolor=BG, padding=6)
        s.map("TCombobox", fieldbackground=[("readonly", BG)], foreground=[("readonly", YEL)],
              selectbackground=[("readonly", BG)], selectforeground=[("readonly", YEL)],
              bordercolor=[("focus", YEL)])
        s.configure("Vertical.TScrollbar", background=CARD2, troughcolor=BG, bordercolor=BG,
                    arrowcolor=YEL, lightcolor=CARD2, darkcolor=CARD2)
        self.option_add("*TCombobox*Listbox.background", BG)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", YEL)
        self.option_add("*TCombobox*Listbox.selectForeground", BG)
        self.option_add("*TCombobox*Listbox.font", (BODY, 13))

    def _header(self):
        h = tk.Frame(self, bg=BG, height=84)
        h.pack(fill="x")
        try:
            self.logo_img = tk.PhotoImage(file=resource("logo_48.png"))
            tk.Label(h, image=self.logo_img, bg=BG).pack(side="left", padx=(22, 14), pady=16)
        except tk.TclError:
            pass
        t = tk.Frame(h, bg=BG)
        t.pack(side="left")
        label(t, "POZDRAV!", 24, YEL, font=HEADX).pack(anchor="w")
        caps(t, f"{len(WORDS)} hrvatskih izraza  ·  learn croatian with sinclair", 9, MUTED).pack(anchor="w")
        Btn(h, "Početna", self.show_home, size=11, pady=6).pack(side="right", padx=22)
        self.strip = tk.Canvas(self, height=12, bg=BG, highlightthickness=0)
        self.strip.pack(fill="x")
        self.strip.bind("<Configure>", lambda e: hazard(self.strip, e.width, 12, 14))

    def say(self, text):
        self.mascot.say(text)

    def poke(self):
        self.say(random.choice(CLICK_LINES).format(**random.choice(WORDS)))

    def _chat_panel(self, side):
        wrap = tk.Frame(side, bg=BG)
        wrap.pack(side="bottom", fill="x", padx=(14, 10), pady=(0, 12))
        row = tk.Frame(wrap, bg=BG)
        row.pack(fill="x")
        box, self.chat = rounded_entry(row, font=(BODY, 13))
        box.pack(side="left", fill="x", expand=True)
        self.chat.insert(0, "Ask Sinclair anything...")
        self.chat.config(fg=MUTED)

        def focus_in(_):
            if self.chat.get() == "Ask Sinclair anything...":
                self.chat.delete(0, "end")
                self.chat.config(fg=YEL)

        self.chat.bind("<FocusIn>", focus_in, add="+")
        self.chat.bind("<Return>", lambda e: (self.send_chat(), "break")[1])
        Btn(row, "Ask", self.send_chat, solid=True, size=10, pady=6).pack(side="left", padx=(6, 0))
        self.ai_link = label(wrap, "", 11, MUTED, cursor="hand2")
        self.ai_link.pack(anchor="w", pady=(4, 0))
        self.ai_link.bind("<Button-1>", lambda e: self.set_ai_key())
        self._update_ai_link()

    def _update_ai_link(self):
        if self.brain.online():
            self.ai_link.config(text="●  online mode on  ·  change key", fg=GREEN, font=(BODY, 11, "italic"))
        else:
            self.ai_link.config(text="○  offline brain  ·  go online", fg=MUTED, font=(BODY, 11, "italic underline"))

    def set_ai_key(self):
        from tkinter import simpledialog
        key = simpledialog.askstring(
            "Go online",
            "Paste your API key to make Sinclair fully smart.\n"
            "It's saved only on this PC (in your AppData folder).\n"
            "Leave it empty and press OK to switch back to the offline brain.",
            parent=self, show="*")
        if key is None:
            return
        self.brain.set_api_key(key)
        self._update_ai_link()
        self.say("Ajmo! I'm online now, ask me anything about Croatia." if key.strip()
                 else f"Back to my offline brain. I still know all {len(WORDS)} phrases!")

    def send_chat(self):
        text = self.chat.get().strip()
        if not text or text == "Ask Sinclair anything...":
            return
        self.chat.delete(0, "end")
        cmd = self.brain.command(text)
        if cmd:
            reply, action = cmd
            if action:
                action()
            self.say(reply)
            return
        if not self.brain.online():
            self.say(self.brain.offline_reply(text))
            return
        self.say("Hmm, let me think...")
        self.chat.config(state="disabled")

        def work():
            try:
                reply = self.brain.ask_online(text)
            except Exception:
                reply = "Ajme, my brain glitched. " + self.brain.offline_reply(text)
            self.after(0, lambda: (self.chat.config(state="normal"), self.say(reply)))

        threading.Thread(target=work, daemon=True).start()

    def clear(self):
        for k in self._keys:
            self.unbind(k)
        self._keys = []
        for w in self.body.winfo_children():
            w.destroy()

    def bind_key(self, key, fn):
        self.bind(key, lambda e: None if self.focus_get() is self.chat else fn())
        self._keys.append(key)

    def pool(self):
        c = self.category.get()
        return [w for w in WORDS if c == "All categories" or w["cat"] == c]

    def pick_session(self, n=SESSION_SIZE):
        words = self.pool()
        random.shuffle(words)
        rank = {"learning": 1, "familiar": 2, "new": 3, "mastered": 4}
        words.sort(key=lambda w: (0 if self.sched.is_due(w) else rank[self.sched.status(w)]))
        return words[:n]

    def topbar(self, title, subtitle=""):
        t = tk.Frame(self.body, bg=BG)
        t.pack(fill="x", pady=(0, 14))
        checker(t, 2, 2, 9).pack(side="left", padx=(0, 14), pady=(4, 0))
        label(t, title.upper(), 22, YEL, font=HEADX).pack(side="left")
        if subtitle:
            label(t, subtitle, 13, MUTED, font=BODY).pack(side="left", padx=16, pady=(8, 0))
        return t

    def status_text(self, w):
        st = STATUS_LABEL[self.sched.status(w)]
        if self.sched.is_due(w):
            st += " · due"
        return st

    def show_home(self):
        self.clear()
        self.session = None
        t = self.sched.today()
        due = self.sched.due_words(WORDS)
        n_new = len(learning.Session(self.sched, WORDS).new)
        n_rev = min(len(due), 12)
        mastered = self.sched.mastered(WORDS)
        learning_n = sum(1 for w in WORDS if self.sched.status(w) in ("learning", "familiar"))
        fresh = sum(1 for w in WORDS if self.sched.status(w) == "new")
        tomorrow = sum(n for d, n in self.sched.forecast(WORDS, 1))

        hero_p = RoundPanel(self.body, fill=CARD, border=YEL, bw=2, radius=16, auto=True)
        hero_p.pack(fill="x")
        hero = hero_p.inner
        inner = tk.Frame(hero, bg=CARD)
        inner.pack(fill="x", padx=22, pady=(14, 8))
        if n_rev or n_new:
            Btn(inner, "Start (Enter)", self.start_practice, solid=True, size=14, pady=14).pack(side="right", padx=(16, 0))
            self.bind_key("<Return>", self.start_practice)
        left = tk.Frame(inner, bg=CARD)
        left.pack(side="left", fill="x", expand=True)
        caps(left, "vježbaj danas  ·  practice today", 10).pack(anchor="w")
        if n_rev or n_new:
            mins = max(3, round((n_rev * 0.4) + n_new * 1.2 + 2))
            head = (f"{n_rev} review{'s' if n_rev != 1 else ''} due" if n_rev else "No reviews due") + \
                   (f"  ·  {n_new} new" if n_new else "")
            label(left, head, 21, WHITE, font=HEADX).pack(anchor="w", pady=(2, 0))
            label(left, f"About {mins} minutes. Type each phrase from an English cue or a travel situation; "
                        "misses come back, then a short check without hints.",
                  13, MUTED, wraplength=520, justify="left").pack(anchor="w", pady=(2, 0))
        else:
            nd = self.sched.next_due(WORDS)
            label(left, "All caught up!", 24, WHITE, font=HEADX).pack(anchor="w", pady=(2, 0))
            label(left, f"Next review {fmt_day(nd, t)}." if nd else "Try a travel situation below.",
                  13, MUTED).pack(anchor="w")
        stats = tk.Frame(hero, bg=CARD)
        stats.pack(fill="x", padx=22, pady=(0, 12))
        for num, txt, col in ((mastered, "mastered", GREEN), (learning_n, "learning", YEL), (fresh, "new", MUTED),
                              (tomorrow, "due tomorrow", TEXT)):
            label(stats, str(num), 16, col, font=HEADX).pack(side="left")
            label(stats, f" {txt}     ", 13, MUTED).pack(side="left")
        info = label(stats, "how does this work?", 12, MUTED, cursor="hand2")
        info.config(font=(BODY, 12, "italic underline"))
        info.pack(side="right")
        info.bind("<Button-1>", lambda e: self.explain_schedule())

        caps(self.body, "travel situations  ·  say it when it counts", 10).pack(anchor="w", pady=(12, 6))
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x")
        for i, sc in enumerate(SCENARIOS):
            ready = sum(1 for l in sc["lines"]
                        if self.sched.step(next(w for w in WORDS if w["hr"] == l["phrase"])) >= 1)
            self._tile(row, i, sc["title"], f"{ready}/{len(sc['lines'])} lines ready",
                       str(i + 1), lambda sc=sc: self.start_scenario(sc), size=12)

        qrow = tk.Frame(self.body, bg=BG)
        qrow.pack(fill="x", pady=(12, 6))
        caps(qrow, "quick practice", 10).pack(side="left")
        label(qrow, "   recognition & extra typing — the daily practice decides mastery", 12, MUTED).pack(side="left")
        cb = ttk.Combobox(qrow, textvariable=self.category, state="readonly", width=22, font=(BODY, 12),
                          values=["All categories"] + list(CATEGORIES))
        cb.pack(side="right")
        tiles = tk.Frame(self.body, bg=BG)
        tiles.pack(fill="x")
        modes = [("Kartice", "Flashcards", "I", self.start_flash), ("Kviz", "Multiple choice", "II", self.start_quiz),
                 ("Piši", "Typing", "III", self.start_typing), ("Riječi", "Phrase list", "IV", self.show_list),
                 ("Izgovor", "Pronunciation", "V", self.show_tips)]
        for i, (hr, en, num, cmd) in enumerate(modes):
            self._tile(tiles, i, hr, en, num, cmd, compact=True)
        rl = label(qrow, "reset progress", 11, RED, cursor="hand2")
        rl.config(font=(BODY, 11, "italic underline"))
        rl.pack(side="right", padx=(0, 14))
        rl.bind("<Button-1>", lambda e: self.reset())

        if self.store.notice:
            self.say(self.store.notice)
            self.store.notice = ""
        elif not self.store.items:
            self.say("Bok! I'm Sinclair. Hit START and we'll learn your first Croatian phrases — "
                     "you'll type them from memory, so they actually stick for your trip.")
        elif n_rev:
            self.say(f"Bok opet! {n_rev} phrase{'s are' if n_rev != 1 else ' is'} due today. "
                     "A few minutes now keeps them ready for your trip.")
        else:
            w = random.choice(WORDS)
            self.say(f"Bok opet! You're up to date.\n\nPhrase of the day:\n{w['hr']}  [{w['pron']}]\n= {w['en']}")

    def explain_schedule(self):
        self.say("Each phrase climbs steps. Type it from memory with no hint on a day it's due and it comes "
                 "back later: 1 day, 3, 7, 14, 30... A hint keeps it where it is; a miss starts it over tomorrow. "
                 "Only your first answer each day counts, and 3 good days = mastered.")

    def _tile(self, parent, i, hr, en, num, cmd, size=13, compact=False):
        border = RoundPanel(parent, fill=BG, border=YEL, bw=2, radius=12, auto=True)
        border.config(cursor="hand2")
        border.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 12, 0))
        parent.columnconfigure(i, weight=1, uniform="tile")
        t = border.inner
        t.config(cursor="hand2")
        top = tk.Frame(t, bg=BG)
        top.pack(fill="x", padx=12, pady=(10 if not compact else 8, 0))
        n = label(top, "" if compact else num, 11, YEL_DIM, font=HEAD, bold=True)
        n.pack(side="left")
        ch = checker(top, 3, 2, 6, bg=BG)
        if not compact:
            ch.pack(side="right")
        a = label(top if compact else t, hr.upper(), size, YEL, font=HEADX, wraplength=150, justify="left")
        if compact:
            a.pack(side="left")
        else:
            a.pack(anchor="w", padx=12, pady=(6, 0))
        b = label(t, en, 12, MUTED, font=BODY)
        b.pack(anchor="w", padx=12, pady=(0, 8 if compact else 12))
        parts = (t, top, n, a, b)

        def paint(hot):
            bg = YEL if hot else BG
            border.recolor(fill=bg)
            for p in parts:
                p.config(bg=bg)
            ch.config(bg=bg)
            a.config(fg=BG if hot else YEL)
            b.config(fg="#3a3000" if hot else MUTED)
            n.config(fg="#3a3000" if hot else YEL_DIM)

        for wdg in (border, ch) + parts:
            wdg.bind("<Button-1>", lambda e: cmd())
            wdg.bind("<Enter>", lambda e: paint(True))
            wdg.bind("<Leave>", lambda e: paint(False))

    def reset(self):
        if messagebox.askyesno(APP_NAME, "Reset all your progress? This cannot be undone."):
            self.store.reset()
            self.show_home()

    def summary(self, title, right, total, again):
        self.clear()
        c = panel(self.body)
        box = tk.Frame(c, bg=CARD)
        box.place(relx=0.5, rely=0.45, anchor="center")
        pct = right / total if total else 0
        msg = "ODLIČNO!" if pct >= 0.8 else "DOBRO!" if pct >= 0.5 else "SAMO NAPRIJED!"
        checker(box, 8, 2, 12, bg=CARD).pack(pady=(0, 18))
        caps(box, title, 11, MUTED, bg=CARD).pack()
        label(box, msg, 40, YEL, font=HEADX).pack(pady=6)
        label(box, f"{right} / {total} correct", 18, GREEN if pct >= 0.5 else RED, bg=CARD).pack(pady=(0, 8))
        label(box, "Quick practice is extra. Mastery comes from typing phrases in Practice today.",
              12, MUTED, bg=CARD).pack(pady=(0, 18))
        row = tk.Frame(box, bg=CARD)
        row.pack()
        Btn(row, "Go again (Enter)", again, solid=True).pack(side="left", padx=6)
        Btn(row, "Home", self.show_home).pack(side="left", padx=6)
        self.bind_key("<Return>", again)
        self.say(f"{right} out of {total}! " + ("Odlično!" if pct >= 0.8 else "Dobro!" if pct >= 0.5 else
                                                 "Nema veze — keep going.") +
                 " Remember: the daily practice is where phrases really stick.")

    def croatian_entry(self, parent, size=24, width=24):
        box, entry = rounded_entry(parent, font=(BODY, size), justify="center", width=width)
        box.config(width=480)
        box.pack(pady=(14, 8))
        for k, ch in ALT_KEYS.items():
            entry.bind(f"<Alt-{k}>", lambda e, ch=ch: (entry.insert("insert", ch), "break")[1])
            entry.bind(f"<Alt-{k.upper()}>", lambda e, ch=ch.upper(): (entry.insert("insert", ch), "break")[1])
        letters = tk.Frame(parent, bg=CARD)
        letters.pack()
        for k, ch in ALT_KEYS.items():
            cell = tk.Frame(letters, bg=CARD)
            cell.pack(side="left", padx=4)
            Btn(cell, ch, lambda ch=ch: (entry.insert("insert", ch), entry.focus_set()), size=15, pady=2,
                font=BODY, upper=False).pack()
            label(cell, f"Alt+{k.upper()}", 9, MUTED).pack()
        entry.focus_set()
        return entry

    def feedback(self, parent, res, w, compact=False):
        f = tk.Frame(parent, bg=CARD)
        f.pack(pady=(10, 0))
        if compact and not res.correct:
            label(f, "NOT YET", 16, RED, font=HEADX).pack()
            line = res.explain(w) if res.kind in ("other_word", "close") else f"It's {w['hr']}."
            label(f, f"{line}   [ {w['pron']} ]", 14, TEXT, wraplength=680).pack(pady=(2, 0))
            return
        if res.correct:
            title = {"exact": "TOČNO!", "spacing": "TOČNO!", "accents": "RIGHT WORD — CHECK THE LETTERS"}[res.kind]
            label(f, title, 18, GREEN, font=HEADX).pack()
        else:
            label(f, "NOT YET", 18, RED, font=HEADX).pack()
            label(f, w["hr"], 26, WHITE, font=HEADX).pack(pady=(2, 0))
        if res.kind == "accents":
            row = tk.Frame(f, bg=CARD)
            row.pack(pady=(4, 0))
            for t_ch, g_ch, same in res.diff:
                lab = label(row, t_ch if t_ch != " " else "  ", 24, TEXT if same else RED, font=BODY, bold=True)
                if not same:
                    lab.config(font=(BODY, 24, "bold underline"))
                lab.pack(side="left")
        if res.kind not in ("exact", "wrong"):
            label(f, res.explain(w), 13, YEL if res.correct else TEXT, wraplength=640, justify="center").pack(pady=(4, 0))
        label(f, f"[ {w['pron']} ]   ·   {w['en']}", 14, MUTED).pack(pady=(4, 0))

    def hint_text(self, w, extra=""):
        first = w["hr"].split()[0]
        shown = first[:2] + "·" * max(0, len(first) - 2)
        more = f"  (+{len(w['hr'].split()) - 1} more word{'s' if len(w['hr'].split()) > 2 else ''})" \
            if len(w["hr"].split()) > 1 else ""
        return f"Starts: {shown}{more}   ·   sounds like [{w['pron']}]" + (f"   ·   {extra}" if extra else "")

    def start_practice(self):
        self.session = learning.Session(self.sched, WORDS)
        if self.session.empty():
            self.say("Nothing due and no new phrases left — you've learned the whole bank! Try a travel situation.")
            return self.show_home()
        self.practice_show()

    def practice_show(self):
        s = self.session
        step = s.current()
        if step is None:
            return self.practice_summary()
        self.clear()
        w = step["word"]
        kind = step["kind"]
        stage = {"teach": "Learn", "recall": "Recall", "final": "Final check — no hints"}[kind]
        self.topbar("Vježbaj", f"{stage}  ·  {s.remaining()} to go")
        c = panel(self.body)
        if kind == "teach":
            return self._teach(c, w)
        self._recall(c, step)

    def _teach(self, c, w):
        caps(c, "new phrase  ·  " + w["cat"], 10, YEL_DIM, bg=CARD).pack(pady=(34, 6))
        if w["cue"]:
            label(c, w["cue"], 15, MUTED, wraplength=640).pack()
        label(c, w["hr"], 42, WHITE, font=HEADX).pack(pady=(10, 0))
        label(c, f"[ {w['pron']} ]", 18, YEL).pack(pady=(4, 0))
        label(c, w["en"], 22, TEXT).pack(pady=(10, 0))
        if w["note"]:
            label(c, w["note"], 13, MUTED, wraplength=640).pack(pady=(10, 0))
        if w["alt"]:
            label(c, "Also accepted: " + ", ".join(w["alt"]), 12, MUTED).pack(pady=(4, 0))
        label(c, "Say it out loud twice. You'll type it from memory in a moment.", 13, MUTED).pack(pady=(24, 10))

        def nxt():
            self.session.advance()
            self.practice_show()

        Btn(c, "Got it (Enter)", nxt, solid=True).pack()
        self.bind_key("<Return>", nxt)
        self.say(f"New one: {w['hr']} — say it like this: {w['pron']}. "
                 + (w["note"] or "Say it out loud, then I'll test you in a bit."))

    def _recall(self, c, step):
        s, w = self.session, step["word"]
        final = step["kind"] == "final"
        row = tk.Frame(c, bg=CARD)
        row.pack(side="bottom", pady=14)
        tag = "second try" if step.get("retry") == 1 else "third try" if step.get("retry") == 2 else ""
        caps(c, ("final check" if final else "say it in croatian") + (f"  ·  {tag}" if tag else ""),
             10, RED if tag else MUTED, bg=CARD).pack(pady=(30, 6))
        if w["cue"]:
            label(c, w["cue"], 20, WHITE, wraplength=660).pack()
            label(c, f"meaning: {w['en']}", 14, MUTED).pack(pady=(2, 0))
        else:
            label(c, w["en"], 30, WHITE).pack()
        entry = self.croatian_entry(c)
        hint_lab = label(c, "", 13, YEL)
        hint_lab.pack(pady=(8, 0))
        out = tk.Frame(c, bg=CARD)
        out.pack()
        state = {"done": False, "hinted": False}

        def check():
            if state["done"]:
                return go_next()
            if not entry.get().strip():
                return
            state["done"] = True
            res = s.answer(entry.get(), hinted=state["hinted"])
            entry.config(state="readonly")
            self.feedback(out, res, w)
            if not res.correct and not final and s._requeue:
                label(out, "It'll come back in a few questions.", 12, MUTED).pack(pady=(6, 0))
            finish_buttons()
            self.say(self._coach(w, res, state["hinted"], final))

        def show_me():
            if state["done"]:
                return
            state["done"] = True
            s.give_up()
            entry.config(state="readonly")
            self.feedback(out, learning.Result("wrong", False, w["hr"]), w)
            if not final:
                label(out, "No problem — it'll come back in a few questions.", 12, MUTED).pack(pady=(6, 0))
            finish_buttons()
            self.say(f"That one's {w['hr']} [{w['pron']}]. Say it out loud once — you'll see it again soon.")

        def hint():
            state["hinted"] = True
            hint_lab.config(text=self.hint_text(w))
            entry.focus_set()

        def finish_buttons():
            for x in row.winfo_children():
                x.destroy()
            Btn(row, "Next (Enter)", go_next, solid=True, width=14).pack()

        def go_next():
            s.advance()
            self.practice_show()

        Btn(row, "Check (Enter)", check, solid=True, width=14).pack(side="left", padx=6)
        if not final:
            Btn(row, "Hint", hint).pack(side="left", padx=6)
        Btn(row, "Show me", show_me, color=MUTED).pack(side="left", padx=6)
        self.bind_key("<Return>", check)
        if final:
            self.say("Final check — no hints this time. Just type what you'd say.")
        elif step.get("retry"):
            self.say("This one again. Take your time.")
        else:
            self.say("Type what you'd say in Croatian. Use Alt+C for č, Alt+S for š and so on — "
                     "or the buttons. Stuck? Hint (counts as helped) or Show me.")

    def _coach(self, w, res, hinted, final):
        if res.correct:
            base = random.choice(["Točno!", "Bravo!", "Odlično!", "Tako je!"])
            if res.kind == "accents":
                return f"{base} Right word — just fix the little marks: {res.explain(w).split(': ', 1)[1]}"
            if hinted:
                return f"{base} With a hint, so I'll bring it back tomorrow to make sure it sticks."
            return f"{base} {w['hr']} [{w['pron']}]"
        msg = res.explain(w)
        return msg + ("" if final else " Say it out loud — it's coming back shortly.")

    def practice_summary(self):
        s = self.session
        info = s.summary()
        t = self.sched.today()
        self.clear()
        self.topbar("Gotovo!", "Done for today")
        c = panel(self.body)
        cols = tk.Frame(c, bg=CARD)
        cols.pack(fill="both", expand=True, padx=22, pady=(18, 8))
        for i in range(3):
            cols.columnconfigure(i, weight=1, uniform="col")

        def column(i, title, color, lines):
            f = tk.Frame(cols, bg=CARD)
            f.grid(row=0, column=i, sticky="nw", padx=(0, 18))
            caps(f, title, 10, color, bg=CARD).pack(anchor="w", pady=(0, 6))
            if not lines:
                label(f, "—", 13, MUTED).pack(anchor="w")
            for text, sub in lines[:9]:
                label(f, text, 14, TEXT, wraplength=230, justify="left").pack(anchor="w")
                if sub:
                    label(f, sub, 11, MUTED, wraplength=230, justify="left").pack(anchor="w", pady=(0, 4))
            if len(lines) > 9:
                label(f, f"+ {len(lines) - 9} more", 12, MUTED).pack(anchor="w")

        column(0, f"from memory ({len(info['recalled'])})", GREEN,
               [(w["hr"], w["en"]) for w in info["recalled"]])
        why = {"wrong": "missed", "hinted": "needed a hint"}
        again = []
        for w in info["again"]:
            rec = s.log[w["hr"]]
            reason = why.get(rec["first"], "")
            if rec["final"] is False:
                reason = (reason + ", " if reason else "") + "missed in final check"
            again.append((w["hr"], f"{w['en']} — {reason}, back tomorrow"))
        column(1, f"another pass ({len(info['again'])})", RED, again)
        nxt = [(f"{fmt_day(d, t).capitalize()}: {n} phrase{'s' if n != 1 else ''}", "") for d, n in info["forecast"]]
        if not nxt and info["next_due"]:
            nxt = [(f"Next review {fmt_day(info['next_due'], t)}", "")]
        nxt.append((f"{info['mastered']} of {len(WORDS)} mastered", "typed from memory on 3+ separate days"))
        column(2, "coming up", YEL, nxt)

        if info["final_total"]:
            label(c, f"Final check without hints: {info['final_right']} / {info['final_total']}", 15,
                  GREEN if info["final_right"] == info["final_total"] else YEL).pack(pady=(4, 4))
        row = tk.Frame(c, bg=CARD)
        row.pack(pady=(6, 18))
        Btn(row, "Home (Enter)", self.show_home, solid=True).pack(side="left", padx=6)
        Btn(row, "Travel situation", lambda: self.start_scenario(random.choice(SCENARIOS))).pack(side="left", padx=6)
        self.bind_key("<Return>", self.show_home)
        n_again = len(info["again"])
        self.say(f"Gotovo! {len(info['recalled'])} recalled from memory" +
                 (f", {n_again} to look at again tomorrow." if n_again else " — clean sweep!") +
                 " Come back tomorrow and I'll have your reviews ready.")
        self.session = None

    def start_scenario(self, sc):
        self.run = learning.ScenarioRun(self.sched, WORDS, sc)
        self.clear()
        self.topbar("Situacija", sc["title"])
        c = panel(self.body)
        caps(c, "your goal", 10, YEL, bg=CARD).pack(pady=(60, 8))
        label(c, sc["goal"], 22, WHITE, wraplength=640).pack()
        label(c, f"{len(sc['lines'])} moments where you'll type what you'd say. "
                 "These phrases then join your daily reviews.", 13, MUTED, wraplength=600).pack(pady=(12, 24))
        Btn(c, "Let's go (Enter)", self.scenario_show, solid=True).pack()
        self.bind_key("<Return>", self.scenario_show)
        self.say(f"{sc['title']}! Imagine you're really there. Read what's happening and type what you'd say.")

    def scenario_show(self):
        run = self.run
        line = run.current()
        if line is None:
            return self.scenario_end()
        w = line["word"]
        self.clear()
        self.topbar("Situacija", f"{run.sc['title']}  ·  {run.i + 1} of {len(run.lines)}")
        c = panel(self.body)
        row = tk.Frame(c, bg=CARD)
        row.pack(side="bottom", pady=14)
        if line.get("situation"):
            label(c, line["situation"], 15, MUTED, wraplength=660).pack(pady=(16, 0))
        if line.get("they"):
            label(c, f"„{line['they']}”", 21, YEL, wraplength=660).pack(pady=(8, 0))
            label(c, line.get("gloss", ""), 13, MUTED).pack()
        label(c, line["task"], 19, WHITE, wraplength=660).pack(pady=(8, 0))
        entry = self.croatian_entry(c, size=22)
        hint_lab = label(c, "", 13, YEL)
        hint_lab.pack(pady=(2, 0))
        out = tk.Frame(c, bg=CARD)
        out.pack()
        state = {"done": False, "hinted": False}

        def check():
            if state["done"]:
                return nxt()
            if not entry.get().strip():
                return
            res = run.answer(entry.get(), hinted=state["hinted"])
            for x in out.winfo_children():
                x.destroy()
            self.feedback(out, res, w, compact=True)
            if res.correct:
                state["done"] = True
                entry.config(state="readonly")
                buttons(done=True)
                self.say(self._coach(w, res, state["hinted"], False).split(" Say it")[0])
            else:
                buttons(done=False)
                self.say(res.explain(w) + " Try typing it once more, or move on.")
                entry.delete(0, "end")

        def show_me():
            run.give_up()
            state["done"] = True
            for x in out.winfo_children():
                x.destroy()
            self.feedback(out, learning.Result("wrong", False, w["hr"]), w, compact=True)
            entry.config(state="readonly")
            buttons(done=True)

        def hint():
            state["hinted"] = True
            hint_lab.config(text=self.hint_text(w, line.get("hint_extra", "")))

        def nxt():
            run.advance()
            self.scenario_show()

        def buttons(done):
            for x in row.winfo_children():
                x.destroy()
            if done:
                Btn(row, "Next (Enter)", nxt, solid=True, width=14).pack()
                return
            Btn(row, "Check (Enter)", check, solid=True, width=14).pack(side="left", padx=6)
            Btn(row, "Hint", hint).pack(side="left", padx=6)
            Btn(row, "Show me", show_me, color=MUTED).pack(side="left", padx=6)
            if run.tries:
                Btn(row, "Skip", nxt, color=MUTED).pack(side="left", padx=6)

        buttons(done=False)
        self.bind_key("<Return>", check)

    def scenario_end(self):
        run = self.run
        self.clear()
        self.topbar("Situacija", run.sc["title"] + "  ·  done")
        c = panel(self.body)
        caps(c, "how it went", 10, YEL, bg=CARD).pack(pady=(28, 10))
        mark = {"unaided": ("✓", GREEN, "from memory"), "hinted": ("~", YEL, "with a hint"),
                "wrong": ("✗", RED, "missed — back tomorrow")}
        for line, outcome in run.results:
            sym, col, txt = mark[outcome]
            r = tk.Frame(c, bg=CARD)
            r.pack(anchor="w", padx=60, pady=2)
            label(r, sym, 16, col, font=SYM, width=2).pack(side="left")
            label(r, line["task"], 14, TEXT).pack(side="left")
            label(r, f"   {line['word']['hr']}  ·  {txt}", 13, MUTED).pack(side="left")
        good = sum(1 for _, o in run.results if o == "unaided")
        label(c, f"{good} of {len(run.results)} from memory. These phrases are now in your daily reviews.",
              14, MUTED).pack(pady=(16, 14))
        row = tk.Frame(c, bg=CARD)
        row.pack()
        Btn(row, "Home (Enter)", self.show_home, solid=True).pack(side="left", padx=6)
        Btn(row, "Try again", lambda: self.start_scenario(run.sc)).pack(side="left", padx=6)
        self.bind_key("<Return>", self.show_home)
        self.say("Gotovo! " + ("You handled that like a local." if good == len(run.results)
                               else "The ones you missed will show up in your daily practice."))

    def start_flash(self):
        self.deck = self.pick_session()
        self.idx = 0
        self.right = 0
        self.flash_card()

    def flash_card(self):
        if self.idx >= len(self.deck):
            return self.summary("Flashcards finished", self.right, len(self.deck), self.start_flash)
        self.clear()
        w = self.deck[self.idx]
        t = self.topbar("Kartice", f"Card {self.idx + 1} of {len(self.deck)}  ·  {w['cat']}")
        tk.Checkbutton(t, text="Show English first", variable=self.flip_first, bg=BG, fg=TEXT, font=(BODY, 13),
                       selectcolor=BG, activebackground=BG, activeforeground=YEL,
                       command=self.flash_card).pack(side="right")
        c = panel(self.body)
        label(c, self.status_text(w), 13, YEL_DIM).place(relx=0.5, rely=0.08, anchor="center")
        mid = tk.Frame(c, bg=CARD)
        mid.place(relx=0.5, rely=0.42, anchor="center")
        en_first = self.flip_first.get()
        if en_first:
            label(mid, w["en"], 32, WHITE).pack()
            self.say(f"How would you say \"{w['en']}\" in Croatian? Think about it, then hit Space.")
        else:
            label(mid, w["hr"], 40, WHITE, font=HEADX).pack()
            label(mid, f"[ {w['pron']} ]", 17, YEL, font=BODY).pack(pady=(6, 0))
            self.say(f"Say it out loud with me: {w['pron']}.\n\nKnow what it means? Hit Space to check.")
        reveal = tk.Frame(mid, bg=CARD)
        reveal.pack(pady=20)
        btns = tk.Frame(c, bg=CARD)
        btns.place(relx=0.5, rely=0.86, anchor="center")

        def show():
            for x in btns.winfo_children():
                x.destroy()
            tk.Frame(reveal, bg=YEL_DIM, height=1, width=360).pack(pady=(0, 18))
            if en_first:
                label(reveal, w["hr"], 34, YEL, font=HEADX).pack()
                label(reveal, f"[ {w['pron']} ]", 16, MUTED).pack()
            else:
                label(reveal, w["en"], 28, YEL).pack()
            Btn(btns, "Not yet (2)", lambda: answer(False), width=14, color=MUTED).pack(side="left", padx=8)
            Btn(btns, "Got it (1)", lambda: answer(True), solid=True, width=14).pack(side="left", padx=8)
            self.bind_key("1", lambda: answer(True))
            self.bind_key("2", lambda: answer(False))
            self.unbind("<space>")
            tip = CATEGORY_TIPS.get(w["cat"], "")
            self.say(f"{w['hr']} = {w['en']}.\n\n{tip}\n\nDid you get it? Be honest!".replace("\n\n\n", "\n"))

        def answer(ok):
            self.sched.recognition(w, ok)
            self.right += ok
            self.idx += 1
            self.flash_card()

        Btn(btns, "Show answer (Space)", show, width=22).pack()
        self.bind_key("<space>", show)

    def start_quiz(self):
        self.deck = self.pick_session()
        self.idx = 0
        self.right = 0
        self.quiz_q()

    def quiz_q(self):
        if self.idx >= len(self.deck):
            return self.summary("Quiz finished", self.right, len(self.deck), self.start_quiz)
        self.clear()
        w = self.deck[self.idx]
        hr_to_en = random.random() < 0.5
        same = [x for x in WORDS if x["cat"] == w["cat"] and x is not w]
        others = [x for x in WORDS if x["cat"] != w["cat"]]
        random.shuffle(same)
        random.shuffle(others)
        opts = (same + others)[:3] + [w]
        random.shuffle(opts)
        key = "en" if hr_to_en else "hr"

        self.topbar("Kviz", f"Question {self.idx + 1} of {len(self.deck)}  ·  Score {self.right}")
        c = panel(self.body)
        caps(c, "what does this mean?" if hr_to_en else "how do you say this in croatian?", 10, MUTED,
             bg=CARD).pack(pady=(38, 8))
        if hr_to_en:
            label(c, w["hr"], 36, WHITE, font=HEADX).pack()
            label(c, f"[ {w['pron']} ]", 16, YEL).pack()
        else:
            label(c, w["en"], 32, WHITE).pack()
        grid = tk.Frame(c, bg=CARD)
        grid.pack(pady=26)
        feedback = label(c, "", 22, TEXT, font=HEADX)
        feedback.pack()
        nxt = tk.Frame(c, bg=CARD)
        nxt.pack(pady=12)
        buttons = []
        state = {"done": False}
        self.say(random.choice(["Pick one — keys 1 to 4 work too.", "Hmm, which one is it?",
                                "Take your time. Polako!", "You've got this. Ajmo!"]))

        def choose(i):
            if state["done"]:
                return
            state["done"] = True
            ok = opts[i] is w
            self.sched.recognition(w, ok)
            self.right += ok
            for j, b in enumerate(buttons):
                b.result(GREEN if opts[j] is w else RED if j == i else None)
            feedback.config(text="TOČNO!" if ok else "KRIVO", fg=GREEN if ok else RED)
            self.say(self.brain.on_answer(w, ok, opts[i]))
            Btn(nxt, "Next (Enter)", go_next, solid=True).pack()
            self.bind_key("<Return>", go_next)

        def go_next():
            self.idx += 1
            self.quiz_q()

        for i, o in enumerate(opts):
            b = Btn(grid, f"{i + 1}   {o[key]}", lambda i=i: choose(i), size=12, width=26, pady=14)
            b.grid(row=i // 2, column=i % 2, padx=8, pady=8)
            buttons.append(b)
            self.bind_key(str(i + 1), lambda i=i: choose(i))

    def start_typing(self):
        self.deck = self.pick_session()
        self.idx = 0
        self.right = 0
        self.type_q()

    def type_q(self):
        if self.idx >= len(self.deck):
            return self.summary("Typing challenge finished", self.right, len(self.deck), self.start_typing)
        self.clear()
        w = self.deck[self.idx]
        self.topbar("Piši", f"Phrase {self.idx + 1} of {len(self.deck)}  ·  Score {self.right}")
        c = panel(self.body)
        row = tk.Frame(c, bg=CARD)
        row.pack(side="bottom", pady=14)
        caps(c, "type this in croatian", 10, MUTED, bg=CARD).pack(pady=(34, 8))
        label(c, w["en"], 32, WHITE).pack()
        entry = self.croatian_entry(c)
        hint_lab = label(c, "", 13, YEL)
        hint_lab.pack(pady=(8, 0))
        out = tk.Frame(c, bg=CARD)
        out.pack()
        state = {"done": False, "hinted": False}
        self.say("Type it in Croatian. Alt+C, Alt+S, Alt+Z, Alt+V and Alt+D give you the special letters.")

        def check():
            if state["done"]:
                return go_next()
            if not entry.get().strip():
                return
            state["done"] = True
            res = learning.grade(entry.get(), w, WORDS)
            outcome = "wrong" if not res.correct else ("hinted" if state["hinted"] else "unaided")
            self.sched.recall(w, outcome)
            entry.config(state="readonly")
            self.feedback(out, res, w)
            self.say(self._coach(w, res, state["hinted"], True))
            self.right += res.correct
            check_btn.set(text="Next (Enter)", solid=True)

        def give_hint():
            state["hinted"] = True
            hint_lab.config(text=self.hint_text(w))

        def go_next():
            self.idx += 1
            self.type_q()

        check_btn = Btn(row, "Check (Enter)", check, solid=True, width=16)
        check_btn.pack(side="left", padx=6)
        Btn(row, "Hint", give_hint).pack(side="left", padx=6)
        self.bind_key("<Return>", check)

    def show_list(self):
        self.clear()
        t = self.topbar("Riječi", f"{len(WORDS)} phrases")
        q = tk.StringVar()
        cat = tk.StringVar(value="All categories")
        ttk.Combobox(t, textvariable=cat, state="readonly", width=20, font=(BODY, 12),
                     values=["All categories"] + list(CATEGORIES)).pack(side="right", padx=(8, 0))
        box, e = rounded_entry(t, textvariable=q, font=(BODY, 13), width=20)
        box.config(width=230)
        box.pack(side="right")
        caps(t, "search", 9, MUTED).pack(side="right", padx=8)
        e.focus_set()

        outer = RoundPanel(self.body, fill=CARD, border=YEL_DIM, bw=1, radius=14, pad=8)
        outer.pack(fill="both", expand=True)
        frame = outer.inner
        cols = ("hr", "en", "pron", "cat", "lvl", "due")
        tree = ttk.Treeview(frame, columns=cols, show="headings")
        for col, name, width in zip(cols, ("Croatian", "English", "Pronunciation", "Category", "Status", "Next review"),
                                    (165, 175, 165, 130, 105, 95)):
            tree.heading(col, text=name.upper())
            tree.column(col, width=width, anchor="w")
        sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        tree.tag_configure("done", foreground=GREEN)
        tree.tag_configure("odd", background="#0f0e0a")

        def fill(*_):
            tree.delete(*tree.get_children())
            s = normalize(q.get(), False)
            n = 0
            for w in WORDS:
                if cat.get() != "All categories" and w["cat"] != cat.get():
                    continue
                if s and s not in normalize(w["hr"], False) and s not in normalize(w["en"]):
                    continue
                st = self.sched.status(w)
                tags = (["done"] if st == "mastered" else []) + (["odd"] if n % 2 else [])
                d = self.sched.due_date(w)
                due = "—" if d is None else fmt_day(d, self.sched.today()) if d > self.sched.today() else "due now"
                flag = "  ⚑" if w["hr"] in REVIEW_FLAGS else ""
                tree.insert("", "end", iid=w["hr"], values=(w["hr"] + flag, w["en"], w["pron"], w["cat"],
                                                            STATUS_LABEL[st], due), tags=tags)
                n += 1

        by_hr = {w["hr"]: w for w in WORDS}

        def picked(_):
            sel = tree.selection()
            if sel:
                w = by_hr[sel[0]]
                extra = []
                if w["alt"]:
                    extra.append("Also accepted: " + ", ".join(w["alt"]))
                if w["note"]:
                    extra.append(w["note"])
                if w["hr"] in REVIEW_FLAGS:
                    extra.append("⚑ Unverified: " + REVIEW_FLAGS[w["hr"]])
                elif CATEGORY_TIPS.get(w["cat"]):
                    extra.append(CATEGORY_TIPS[w["cat"]])
                self.say(f"{w['hr']}  [{w['pron']}]\n= {w['en']}\n\n" + "\n".join(extra))

        tree.bind("<<TreeviewSelect>>", picked)
        q.trace_add("write", fill)
        cat.trace_add("write", fill)
        fill()
        self.say(f"All {len(WORDS)} phrases are here. Search in English or Croatian (accents optional). "
                 "Click one and I'll tell you about it. ⚑ marks wording worth checking with a local.")

    def show_tips(self):
        self.clear()
        self.topbar("Izgovor", "Croatian is spelled exactly as it sounds")
        c = panel(self.body)
        g = tk.Frame(c, bg=CARD)
        g.pack(padx=30, pady=20, anchor="w")
        for i, (letter, sound, ex) in enumerate(PRONUNCIATION_TIPS):
            r, col = divmod(i, 2)
            cell = tk.Frame(g, bg=CARD)
            cell.grid(row=r, column=col, sticky="w", padx=(0, 50), pady=6)
            label(cell, letter, 26, YEL, font=HEADX, width=3, anchor="w").pack(side="left")
            txt = tk.Frame(cell, bg=CARD)
            txt.pack(side="left")
            label(txt, sound, 14, TEXT, True).pack(anchor="w")
            label(txt, ex, 13, MUTED).pack(anchor="w")
        label(c, "Stress usually falls on the first syllable. Vowels are short and pure: "
                 "a (ah), e (eh), i (ee), o (oh), u (oo).", 14, MUTED, wraplength=760, justify="left").pack(
            anchor="w", padx=30, pady=(4, 16))
        self.say("Good news: every Croatian letter always makes the same sound. Learn these 12 and you can read "
                 "any sign in the country. Č is hard, Ć is soft — like 'church' vs 'cheese'.")


if __name__ == "__main__":
    App().mainloop()
