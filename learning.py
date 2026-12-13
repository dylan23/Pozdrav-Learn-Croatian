import datetime as _dt
import difflib
import json
import os
import random
import re
import unicodedata

INTERVALS = [1, 3, 7, 14, 30, 60, 120]
MASTERED_STEP = 3
FORMAT_VERSION = 2


def today():
    forced = os.environ.get("POZDRAV_TODAY")
    if forced:
        return _dt.date.fromisoformat(forced)
    return _dt.date.today()


_PUNCT = ".,!?;:\"'„“”‚‘’`´¡¿()[]"


def norm(s):
    s = (s or "").strip().lower().replace("…", " ").replace("...", " ")
    for ch in _PUNCT:
        s = s.replace(ch, " ")
    s = s.replace("-", " ")
    return " ".join(s.split())


def strip_marks(s):
    s = s.replace("đ", "dj").replace("Đ", "Dj")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def squash(s):
    return norm(s).replace(" ", "")


def _base(form):
    return norm(form), ("..." in form or "…" in form)


def forms_of(word, extra=()):
    return [word["hr"], *word.get("alt", ()), *extra]


class Result:

    def __init__(self, kind, correct, form, diff=None, other=None):
        self.kind, self.correct, self.form, self.diff, self.other = kind, correct, form, diff, other

    def changes(self):
        return [(g, t) for t, g, same in (self.diff or []) if not same]

    def explain(self, word):
        if self.kind == "exact":
            return "Correct."
        if self.kind == "spacing":
            return f"Correct. It's written: {self.form}"
        if self.kind == "accents":
            fixes = ", ".join(f"{g or '?'} → {t}" for g, t in self.changes())
            return f"Right word, but check the letters: {fixes}. Written: {self.form}"
        if self.kind == "other_word":
            o = self.other
            return f"'{o['hr']}' is a different word: it means '{o['en']}'. You need {word['hr']} ({word['en']})."
        if self.kind == "close":
            return f"Almost — a letter or two off. It's {word['hr']}."
        if self.kind == "empty":
            return "Type your answer first."
        return f"Not quite. It's {word['hr']}."


def _matches(guess_norm, form, use_squash=False, strip=False):
    base, slot = _base(form)
    g, b = guess_norm, base
    if use_squash:
        g, b = g.replace(" ", ""), b.replace(" ", "")
    if strip:
        g, b = strip_marks(g), strip_marks(b)
    if g == b:
        return True
    if slot:
        rest = g[len(b):]
        return g.startswith(b) and (rest.startswith(" ") or (use_squash and rest != ""))
    return False


def accent_diff(guess, form):
    base, _ = _base(form)
    g = squash(guess)
    out, i = [], 0
    for t in base:
        if t == " ":
            out.append((" ", " ", True))
            continue
        need = len(strip_marks(t))
        seg = g[i:i + need]
        i += need
        out.append((t, seg, seg == t))
    return out


def grade(guess, word, bank, extra=()):
    g = norm(guess)
    forms = forms_of(word, extra)
    if not g:
        return Result("empty", False, word["hr"])
    for f in forms:
        if _matches(g, f):
            return Result("exact", True, f)
    for f in forms:
        if _matches(g, f, use_squash=True):
            return Result("spacing", True, f)
    other = _other_exact(g, word, bank)
    if other:
        return Result("other_word", False, word["hr"], other=other)
    for f in forms:
        if _matches(g, f, use_squash=True, strip=True):
            return Result("accents", True, f, diff=accent_diff(guess, f))
    other = _other_loose(g, word, bank)
    if other:
        return Result("other_word", False, word["hr"], other=other)
    best = max(difflib.SequenceMatcher(None, strip_marks(g.replace(" ", "")),
                                       strip_marks(_base(f)[0].replace(" ", ""))).ratio() for f in forms)
    if best >= 0.75 and len(g) >= 3:
        return Result("close", False, word["hr"])
    return Result("wrong", False, word["hr"])


def _other_exact(g, word, bank):
    for w in bank:
        if w is word or w["hr"] == word["hr"]:
            continue
        if any(_matches(g, f, use_squash=True) and not _base(f)[1] for f in forms_of(w)):
            return w
    return None


def _other_loose(g, word, bank):
    for w in bank:
        if w is word or w["hr"] == word["hr"]:
            continue
        if any(_matches(g, f, use_squash=True, strip=True) and not _base(f)[1] for f in forms_of(w)):
            return w
    return None


def collisions(bank):
    seen, out = {}, []
    for w in bank:
        for f in forms_of(w):
            k = strip_marks(squash(f))
            if k in seen and seen[k]["hr"] != w["hr"]:
                out.append((seen[k]["hr"], w["hr"]))
            seen.setdefault(k, w)
    return out


class Store:

    def __init__(self, path, clock=today):
        self.path = path
        self.clock = clock
        self.notice = ""
        self.items = {}
        self.meta = {}
        self._load()

    def _load(self):
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
            try:
                os.replace(self.path, self.path.replace(".json", f".unreadable-{stamp}.json"))
                self.notice = "Your old progress file couldn't be read, so I saved a copy and started fresh."
            except OSError:
                pass
            return
        if isinstance(raw, dict) and raw.get("version") == FORMAT_VERSION:
            self.items = raw.get("items", {})
            self.meta = raw.get("meta", {})
            return
        if isinstance(raw, dict):
            self._upgrade_v1(raw)

    def _upgrade_v1(self, raw):
        backup = self.path.replace(".json", ".v1-backup.json")
        if not os.path.exists(backup):
            with open(backup, "w", encoding="utf-8") as fh:
                json.dump(raw, fh, ensure_ascii=False, indent=1)
        t = self.clock().isoformat()
        for hr, e in raw.items():
            if not isinstance(e, dict):
                continue
            level = int(e.get("level", 0) or 0)
            self.items[hr] = {
                "step": 1 if level >= 3 else 0, "due": t, "introduced": t, "last_graded": None,
                "unaided": 0, "hinted": 0, "lapses": 0, "recognized": int(e.get("right", 0) or 0),
                "legacy": {"level": level, "right": e.get("right", 0), "wrong": e.get("wrong", 0)},
            }
        self.meta = {"upgraded_from_v1": t}
        self.notice = (f"I upgraded your progress ({len(self.items)} phrases). Everything you'd seen is due "
                       "for a quick typed check so the new schedule starts from what you can recall.")
        self.save()

    def save(self):
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"version": FORMAT_VERSION, "meta": self.meta, "items": self.items},
                          fh, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def reset(self):
        self.items, self.meta = {}, {}
        self.save()


class Scheduler:
    def __init__(self, store, clock=None):
        self.store = store
        self.clock = clock or store.clock

    def today(self):
        return self.clock()

    def _day(self, iso):
        return _dt.date.fromisoformat(iso)

    def entry(self, w):
        return self.store.items.get(w["hr"])

    def introduced(self, w):
        e = self.entry(w)
        return bool(e and e.get("introduced"))

    def step(self, w):
        e = self.entry(w)
        return e["step"] if e and e.get("introduced") else -1

    def due_date(self, w):
        e = self.entry(w)
        return self._day(e["due"]) if e and e.get("introduced") else None

    def is_due(self, w):
        d = self.due_date(w)
        return d is not None and d <= self.today()

    def status(self, w):
        s = self.step(w)
        if s < 0:
            return "new"
        if s >= MASTERED_STEP:
            return "mastered"
        return "learning" if s <= 1 else "familiar"

    def mastered(self, words):
        return sum(1 for w in words if self.step(w) >= MASTERED_STEP)

    def _ensure(self, w):
        e = self.store.items.get(w["hr"])
        if e is None:
            e = {"step": 0, "due": None, "introduced": None, "last_graded": None,
                 "unaided": 0, "hinted": 0, "lapses": 0, "recognized": 0}
            self.store.items[w["hr"]] = e
        return e

    def _set_due(self, e, days):
        e["due"] = (self.today() + _dt.timedelta(days=days)).isoformat()

    def recall(self, w, outcome):
        e = self._ensure(w)
        t = self.today().isoformat()
        first_time = not e.get("introduced")
        if first_time:
            e["introduced"] = t
            e["step"] = 0
        if e.get("last_graded") == t and not first_time:
            if outcome == "wrong":
                self._pull_in(e, 1)
            self.store.save()
            return False
        e["last_graded"] = t
        if outcome == "unaided":
            e["unaided"] += 1
            if not first_time and self._day(e["due"]) <= self.today():
                e["step"] = min(e["step"] + 1, len(INTERVALS) - 1)
            self._set_due(e, INTERVALS[e["step"]])
        elif outcome == "hinted":
            e["hinted"] += 1
            self._set_due(e, 1)
        else:
            e["lapses"] += 1
            e["step"] = 0
            self._set_due(e, 1)
        self.store.save()
        return True

    def _pull_in(self, e, days):
        target = self.today() + _dt.timedelta(days=days)
        if e.get("due") is None or self._day(e["due"]) > target:
            e["due"] = target.isoformat()

    def final_miss(self, w):
        self._pull_in(self._ensure(w), 1)
        self.store.save()

    def recognition(self, w, ok):
        e = self._ensure(w)
        if not e.get("introduced"):
            e["introduced"] = self.today().isoformat()
            e["step"] = 0
            e["due"] = self.today().isoformat()
        if ok:
            e["recognized"] += 1
        else:
            self._pull_in(e, 1)
        self.store.save()

    def due_words(self, words):
        due = [w for w in words if self.is_due(w)]
        due.sort(key=lambda w: (self.due_date(w), self.step(w), -self.entry(w).get("lapses", 0)))
        return due

    def new_words(self, words):
        return [w for w in words if not self.introduced(w)]

    def forecast(self, words, days=7):
        t = self.today()
        out = []
        for k in range(1, days + 1):
            d = t + _dt.timedelta(days=k)
            n = sum(1 for w in words if self.due_date(w) == d)
            if n:
                out.append((d, n))
        return out

    def next_due(self, words):
        later = [self.due_date(w) for w in words if self.due_date(w) and self.due_date(w) > self.today()]
        return min(later) if later else None


class Session:

    GAP = 3
    MAX_RETRIES = 2

    def __init__(self, sched, words, max_reviews=12, max_new=None, rng=None):
        self.sched, self.words = sched, words
        self.rng = rng or random.Random()
        due = sched.due_words(words)
        self.reviews = due[:max_reviews]
        if max_new is None:
            max_new = 4 if len(due) <= 8 else 2 if len(due) <= 14 else 0
        self.new = sched.new_words(words)[:max_new]
        self.log = {}
        self.queue = self._plan()
        self.phase = "main"
        self._requeue = None
        self.final_items = []

    def _plan(self):
        revs = list(self.reviews)
        self.rng.shuffle(revs)
        q = []
        for pair in (self.new[i:i + 2] for i in range(0, len(self.new), 2)):
            q += [{"kind": "teach", "word": w} for w in pair]
            for w in pair:
                if revs:
                    q.append({"kind": "recall", "word": revs.pop()})
                q.append({"kind": "recall", "word": w})
        q += [{"kind": "recall", "word": w} for w in revs]
        return q

    def empty(self):
        return not self.reviews and not self.new

    def current(self):
        return self.queue[0] if self.queue else None

    def remaining(self):
        return len(self.queue)

    def answer(self, guess, hinted=False):
        step = self.current()
        w = step["word"]
        res = grade(guess, w, self.words)
        rec = self.log.setdefault(w["hr"], {"word": w, "first": None, "attempts": [], "final": None,
                                            "res": None})
        if step["kind"] == "final":
            rec["final"] = res.correct
            if not res.correct:
                self.sched.final_miss(w)
            return res
        outcome = "wrong" if not res.correct else ("hinted" if hinted else "unaided")
        rec["attempts"].append(outcome)
        if rec["first"] is None:
            rec["first"] = outcome
            rec["res"] = res.kind
            self.sched.recall(w, outcome)
        if not res.correct and step.get("retry", 0) < self.MAX_RETRIES:
            self._requeue = {"kind": "recall", "word": w, "retry": step.get("retry", 0) + 1}
        return res

    def give_up(self):
        step = self.current()
        w = step["word"]
        rec = self.log.setdefault(w["hr"], {"word": w, "first": None, "attempts": [], "final": None, "res": None})
        if step["kind"] == "final":
            rec["final"] = False
            self.sched.final_miss(w)
            return
        rec["attempts"].append("wrong")
        if rec["first"] is None:
            rec["first"] = "wrong"
            rec["res"] = "gave_up"
            self.sched.recall(w, "wrong")
        if step.get("retry", 0) < self.MAX_RETRIES:
            self._requeue = {"kind": "recall", "word": w, "retry": step.get("retry", 0) + 1}

    def advance(self):
        if self.queue:
            self.queue.pop(0)
        if self._requeue:
            if self.queue:
                pos, seen = len(self.queue), 0
                for k, st in enumerate(self.queue):
                    if st["kind"] != "teach":
                        seen += 1
                        if seen == self.GAP:
                            pos = k + 1
                            break
                self.queue.insert(pos, self._requeue)
            self._requeue = None
        if not self.queue and self.phase == "main":
            self.phase = "final"
            self.queue = [{"kind": "final", "word": w} for w in self._final_items()]
            self.final_items = [s["word"] for s in self.queue]
        if not self.queue:
            self.phase = "done"
        return self.current()

    def _final_items(self, cap=6):
        weak = [r["word"] for r in self.log.values() if r["first"] in ("wrong", "hinted")]
        fresh = [w for w in self.new if w not in weak]
        items = (weak + fresh)[:cap]
        if len(items) < 3:
            solid = [r["word"] for r in self.log.values() if r["first"] == "unaided" and r["word"] not in items]
            self.rng.shuffle(solid)
            items += solid[:3 - len(items)]
        self.rng.shuffle(items)
        if len(items) > 1 and self.log and items[0] is list(self.log.values())[-1]["word"]:
            items.append(items.pop(0))
        return items

    def summary(self):
        recalled = [r["word"] for r in self.log.values() if r["first"] == "unaided" and r["final"] is not False]
        again = [r["word"] for r in self.log.values() if r["first"] in ("wrong", "hinted") or r["final"] is False]
        final = [r for r in self.log.values() if r["final"] is not None]
        return {
            "recalled": recalled,
            "again": again,
            "final_right": sum(1 for r in final if r["final"]),
            "final_total": len(final),
            "forecast": self.sched.forecast(self.words, 7),
            "next_due": self.sched.next_due(self.words),
            "mastered": self.sched.mastered(self.words),
        }


class ScenarioRun:

    def __init__(self, sched, words, scenario):
        self.sched, self.words, self.sc = sched, words, scenario
        by_hr = {w["hr"]: w for w in words}
        self.lines = [dict(line, word=by_hr[line["phrase"]]) for line in scenario["lines"]]
        self.i = 0
        self.tries = 0
        self.results = []

    def current(self):
        return self.lines[self.i] if self.i < len(self.lines) else None

    def answer(self, guess, hinted=False):
        line = self.current()
        res = grade(guess, line["word"], self.words, extra=line.get("accept", ()))
        self.tries += 1
        if self.tries == 1:
            outcome = "wrong" if not res.correct else ("hinted" if hinted else "unaided")
            self.results.append((line, outcome))
            self.sched.recall(line["word"], outcome)
        return res

    def give_up(self):
        if self.tries == 0:
            self.results.append((self.current(), "wrong"))
            self.sched.recall(self.current()["word"], "wrong")
        self.tries += 1

    def advance(self):
        self.i += 1
        self.tries = 0
        return self.current()
