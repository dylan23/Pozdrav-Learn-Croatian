import json
import os
import random
import re
import unicodedata

from words import CATEGORIES, PRONUNCIATION_TIPS, WORDS

MODEL = "claude-opus-5-5"
SYSTEM = """You are Sinclair, a friendly, funny Croatian tutor living inside a desktop app called "Pozdrav!" \
that teaches travellers 400 essential Croatian phrases. You appear as a talking head in a speech bubble, so:
- Keep every reply short: at most 60 words, plain text, no markdown, no bullet points, no emoji.
- When you give a Croatian word or phrase, add a simple English-style pronunciation in square brackets, \
with the stressed syllable in capitals, e.g. Hvala [HVAH-lah].
- Sprinkle in an occasional Croatian exclamation (Bravo! Ajmo! Nema veze!) but always be understandable.
- You can answer anything about Croatian language, culture, food and travel. If asked something unrelated, \
answer briefly and steer back to learning Croatian.
- Each user message starts with a bracketed note about the learner's progress; use it to personalise advice \
(e.g. suggest their weakest category) but don't repeat it back verbatim."""


def _strip(s):
    s = s.replace("đ", "dj").replace("Đ", "Dj")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return " ".join(s.split())


STOP = {"the", "a", "an", "to", "in", "my", "of", "is", "it", "please", "croatian", "word", "for", "say", "i"}


def _alts(en):
    en = re.sub(r"\(.*?\)", "", en)
    return [_strip(p) for p in re.split(r"/|,", en) if _strip(p)]


def find_english(q):
    q = _strip(q)
    qt = [t for t in q.split() if t not in STOP]
    if not qt:
        return None
    best, score = None, 0
    for w in WORDS:
        for alt in _alts(w["en"]):
            at = [t for t in alt.split() if t not in STOP]
            if alt == q or at == qt:
                s = 100
            elif at and all(t in qt for t in at):
                s = 60 + len(at)
            elif at and all(t in at for t in qt):
                s = 50 + len(qt)
            else:
                s = 0
            if s > score:
                best, score = w, s
    return best if score >= 50 else None


def find_croatian(q):
    q = _strip(q)
    if not q:
        return None
    for w in WORDS:
        if _strip(w["hr"]) == q:
            return w
    for w in WORDS:
        h = _strip(w["hr"])
        if len(q) >= 3 and (q in h.split() or (len(q) >= 4 and q in h)):
            return w
    return None


class Brain:
    def __init__(self, app):
        self.app = app
        self.streak = 0
        self.best_streak = 0
        self.history = []
        self.settings_path = os.path.join(os.path.dirname(app.store.path), "settings.json")
        try:
            with open(self.settings_path, encoding="utf-8") as fh:
                self.settings = json.load(fh)
        except (OSError, ValueError):
            self.settings = {}

    def api_key(self):
        return self.settings.get("api_key") or os.environ.get("ANTHROPIC_API_KEY", "")

    def set_api_key(self, key):
        if key:
            self.settings["api_key"] = key.strip()
        else:
            self.settings.pop("api_key", None)
        self.history = []
        try:
            with open(self.settings_path, "w", encoding="utf-8") as fh:
                json.dump(self.settings, fh)
        except OSError:
            pass

    def online(self):
        return bool(self.api_key())

    def ask_online(self, text):
        import anthropic

        client = anthropic.Anthropic(api_key=self.api_key(), max_retries=2, timeout=60.0)
        self.history.append({"role": "user", "content": f"[{self.progress_note()}]\n\n{text}"})
        try:
            resp = client.beta.messages.create(
                model=MODEL,
                max_tokens=2048,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                output_config={"effort": "low"},
                system=SYSTEM,
                messages=self.history,
            )
        except anthropic.AuthenticationError:
            self.history.pop()
            return "Ajme, that API key didn't work. Click 'online mode' under the chat box to fix it."
        except anthropic.RateLimitError:
            self.history.pop()
            return "Polako! Too many questions at once — give me a few seconds and ask again."
        except anthropic.APIConnectionError:
            self.history.pop()
            return "I can't reach the internet right now. " + self.offline_reply(text)
        except anthropic.APIStatusError as e:
            self.history.pop()
            body = e.body if isinstance(e.body, dict) else {}
            detail = (body.get("error") or {}).get("message", "") if isinstance(body.get("error"), dict) else ""
            if "credit balance" in detail.lower():
                return ("My online brain is out of credit, add credits to your API account. "
                        "Until then, offline me: "
                        + self.offline_reply(text))
            reason = f": {detail}" if detail else ""
            return f"Online mode said no (error {e.status_code}{reason}). Offline answer: " + self.offline_reply(text)
        self.history.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason == "refusal":
            return "Hmm, I can't help with that one. Ask me something about Croatian instead!"
        reply = " ".join(b.text for b in resp.content if b.type == "text").strip()
        return reply or "Hmm, I lost my words there. Try asking again?"

    def progress_note(self):
        s = self.app.sched
        done = s.mastered(WORDS)
        due = len(s.due_words(WORDS))
        return (f"Learner has mastered {done}/{len(WORDS)} phrases (typed from memory on 3+ days); "
                f"{due} due today; weakest category: {self.weakest_category()}; "
                f"current answer streak {self.streak}, best {self.best_streak}.")

    def weakest_category(self):
        s = self.app.sched
        scores = {c: sum(max(s.step(w), 0) for w in WORDS if w["cat"] == c) / len(items)
                  for c, items in CATEGORIES.items()}
        return min(scores, key=scores.get)

    def stats_line(self):
        s = self.app.sched
        items = self.app.store.items.values()
        done = s.mastered(WORDS)
        unaided = sum(e.get("unaided", 0) for e in items)
        helped = sum(e.get("hinted", 0) + e.get("lapses", 0) for e in items)
        due = len(s.due_words(WORDS))
        mem = (f"{round(100 * unaided / (unaided + helped))}% of your typed answers came from memory"
               if unaided + helped else "no typed answers yet")
        return (f"You've mastered {done} of {len(WORDS)} phrases and {mem}. {due} due today. "
                f"Your weakest area is {self.weakest_category()}.")

    def command(self, text):
        t = _strip(text)
        if re.search(r"\b(quiz|test) me\b|\bstart (a )?quiz\b", t):
            return "Ajmo! Quiz time.", self.app.start_quiz
        if re.search(r"\bpracti[sc]e\b|\breviews?\b|\bdaily\b", t):
            return "Ajmo! Today's practice.", self.app.start_practice
        if re.search(r"\bflash ?cards?\b", t):
            return "Flashcards it is. Say each one out loud!", self.app.start_flash
        if re.search(r"\btyping\b|\bspell", t):
            return "Typing challenge! Don't worry about the accents too much.", self.app.start_typing
        if re.search(r"\bhow am i doing\b|\bmy (progress|stats|score)\b|\bstats\b", t):
            return self.stats_line(), None
        if re.search(r"\bwhat should i (learn|study|practi[sc]e)\b|\bwhat next\b|\brecommend", t):
            cat = self.weakest_category()

            def go():
                self.app.category.set(cat)
                self.app.start_flash()
            return f"Let's work on {cat} — that's your weakest area. Starting flashcards for it now!", go
        return None

    def offline_reply(self, text):
        t = _strip(text)
        if not t:
            return "Say something! Ask me how to say a word, or type 'quiz me'."
        if re.fullmatch(r"(bok|hi|hello|hey|zdravo|pozdrav|dobar dan|yo)( sinclair)?", t):
            return random.choice(["Bok! Kako si? (How are you?) Ask me how to say anything on your trip.",
                                  "Dobar dan! Ready to learn? Try 'how do you say beach?'"])
        if re.fullmatch(r"(hvala|thanks|thank you|thx|ty)( (so much|a lot|lijepa|sinclair))*", t):
            return "Nema na čemu! [NEH-mah nah CHEH-moo] — you're welcome!"
        if re.search(r"\b(who are you|your name)\b", t):
            return "Ja sam Sinclair [yah sahm SIN-klair] — I am Sinclair, your Croatian guide!"

        letters = {_strip(l): (l, s, e) for l, s, e in PRONUNCIATION_TIPS}
        m = re.search(r"\b(pronounce|sound|say the letter)\b", t)
        if m:
            for raw in re.findall(r"[a-zčćđšž]+", text.lower()):
                for l, s, e in PRONUNCIATION_TIPS:
                    if raw == l:
                        return f"'{l}' sounds like {s}. Example: {e}."

        patterns_en = [r"how (?:do|would|can) (?:you|i) say (.+)", r"what(?: s| is) (.+?) in croatian",
                       r"croatian (?:word )?for (.+)", r"translate (.+)", r"how to say (.+)", r"word for (.+)"]
        for p in patterns_en:
            m = re.search(p, t)
            if m:
                q = re.sub(r"\bin croatian\b", "", m.group(1))
                w = find_english(q) or find_croatian(q)
                if w:
                    return self.describe(w, english_first=True)
                return (f"'{q.strip()}' isn't in my phrase bank, sorry! "
                        "Go online (under the chat box) and I can translate anything.")
        m = re.search(r"what does (.+?) mean|what is (.+)|meaning of (.+)", t)
        if m:
            q = next(g for g in m.groups() if g)
            w = find_croatian(q) or find_english(q)
            if w:
                return self.describe(w)
        w = find_croatian(t) or find_english(t)
        if w:
            return self.describe(w)
        return random.choice([
            "Hmm, I didn't catch that. Try 'how do you say water?', 'what does hvala mean?', "
            "'how am I doing?' or 'quiz me'.",
            "I'm still a simple Sinclair offline! Go online under the chat box and I can answer anything.",
        ])

    def describe(self, w, english_first=False):
        tip = random.choice(["Say it out loud three times!", "Add it to your mental suitcase.",
                             "The locals will love that one.", f"It's in {w['cat']}."])
        if english_first:
            return f"'{w['en']}' is {w['hr']}  [{w['pron']}]. {tip}"
        return f"{w['hr']}  [{w['pron']}] means '{w['en']}'. {tip}"

    def on_answer(self, w, ok, picked=None):
        entry = self.app.store.items.get(w["hr"], {})
        if ok:
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
            if self.streak in (3, 5) or self.streak % 10 == 0:
                return f"{self.streak} in a row! Gori si! (You're on fire!)"
            if entry.get("step", 0) >= 3:
                return f"That's {w['hr']} mastered! ★★★ Bravo!"
            return random.choice(["Točno! Bravo!", "Odlično! You're a natural.", "Super! Keep it going.",
                                  "Tako je! That's it.", "Savršeno! Perfect."]) + f"  {w['hr']} [{w['pron']}]"
        lost = self.streak
        self.streak = 0
        lines = []
        if lost >= 3:
            lines.append(f"Ajme, there goes your {lost}-answer streak!")
        if picked is not None and picked is not w:
            lines.append(f"You picked {picked['hr']} — that means '{picked['en']}'.")
        lines.append(f"The answer is {w['hr']} [{w['pron']}] = {w['en']}.")
        if entry.get("lapses", 0) >= 3:
            lines.append(f"This one keeps tripping you up — try saying '{w['hr']}' out loud 5 times right now.")
        else:
            lines.append(random.choice(["Nema veze — you'll get it next time.", "Polako, polako. Next one!"]))
        return " ".join(lines)
