import datetime as dt
import json
import os
import random
import tempfile
import unittest

import learning
from learning import Scheduler, Session, Store, grade
from scenarios import SCENARIOS
from words import WORDS

BY = {w["hr"]: w for w in WORDS}


class Clock:
    def __init__(self, day="2026-12-01"):
        self.d = dt.date.fromisoformat(day)

    def __call__(self):
        return self.d

    def advance(self, days):
        self.d += dt.timedelta(days=days)


def fresh(tmp, clock):
    store = Store(os.path.join(tmp, "progress.json"), clock=clock)
    return store, Scheduler(store)


def answer_correctly(session):
    step = session.current()
    if step["kind"] == "teach":
        return session.advance()
    session.answer(step["word"]["hr"])
    return session.advance()


class Grading(unittest.TestCase):
    def test_exact_and_punctuation_and_spacing(self):
        w = BY["Račun, molim"]
        self.assertEqual(grade("Račun, molim", w, WORDS).kind, "exact")
        self.assertEqual(grade("  račun molim!! ", w, WORDS).kind, "exact")
        r = grade("Dobardan", BY["Dobar dan"], WORDS)
        self.assertEqual((r.kind, r.correct), ("spacing", True))

    def test_diacritic_only_answer_shows_what_changed(self):
        r = grade("racun molim", BY["Račun, molim"], WORDS)
        self.assertEqual((r.kind, r.correct), ("accents", True))
        self.assertEqual(r.changes(), [("c", "č")])
        self.assertIn("c → č", r.explain(BY["Račun, molim"]))
        r = grade("dovidjenja", BY["Doviđenja"], WORDS)
        self.assertEqual(r.kind, "accents")
        self.assertEqual(r.changes(), [("dj", "đ")])
        r = grade("zivjeli", BY["Živjeli!"], WORDS)
        self.assertEqual(r.changes(), [("z", "ž")])

    def test_a_different_word_is_never_accepted(self):
        r = grade("sto", BY["Što?"], WORDS)
        self.assertEqual((r.kind, r.correct, r.other["hr"]), ("other_word", False, "Sto"))
        self.assertTrue(grade("sto", BY["Sto"], WORDS).correct)
        r = grade("hvala", BY["Hvala lijepa"], WORDS)
        self.assertEqual((r.kind, r.correct), ("other_word", False))
        self.assertFalse(grade("gdje", BY["Gdje je...?"], WORDS).correct)

    def test_variants_belong_to_their_phrase_only(self):
        self.assertTrue(grade("Vegetarijanka", BY["Vegetarijanac"], WORDS).correct)
        self.assertTrue(grade("Izgubila sam se", BY["Izgubio sam se"], WORDS).correct)
        self.assertTrue(grade("Do viđenja", BY["Doviđenja"], WORDS).correct)
        self.assertFalse(grade("Vegetarijanka", BY["Bez mesa"], WORDS).correct)

    def test_slot_phrases(self):
        self.assertTrue(grade("Gdje je plaža?", BY["Gdje je...?"], WORDS).correct)
        self.assertTrue(grade("Zovem se Ana", BY["Zovem se..."], WORDS).correct)
        self.assertFalse(grade("Zovem", BY["Zovem se..."], WORDS).correct)

    def test_near_miss_is_wrong_but_labelled(self):
        r = grade("hvla", BY["Hvala"], WORDS)
        self.assertEqual((r.kind, r.correct), ("close", False))

    def test_only_known_collision(self):
        self.assertEqual(learning.collisions(WORDS), [("Što?", "Sto")])


class Storage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "progress.json")
        self.clock = Clock()

    def test_fresh_install(self):
        store, sched = fresh(self.tmp, self.clock)
        self.assertEqual(store.items, {})
        s = Session(sched, WORDS, rng=random.Random(1))
        self.assertEqual((len(s.reviews), len(s.new)), (0, 4))
        self.assertEqual(s.current()["kind"], "teach")
        while s.phase != "done":
            answer_correctly(s)
        with open(self.path, encoding="utf-8") as fh:
            saved = json.load(fh)
        self.assertEqual(saved["version"], 2)
        for w in s.new:
            e = saved["items"][w["hr"]]
            self.assertEqual((e["step"], e["due"]), (0, "2026-12-02"))
        self.assertEqual(len(s.summary()["recalled"]), 4)

    def test_legacy_save_upgrades_once_with_backup(self):
        legacy = {"Hvala": {"level": 4, "right": 6, "wrong": 1}, "Pivo": {"level": 1, "right": 1, "wrong": 2}}
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(legacy, fh)
        store, sched = fresh(self.tmp, self.clock)
        self.assertIn("upgraded", store.notice)
        self.assertEqual(store.items["Hvala"]["step"], 1)
        self.assertEqual(store.items["Pivo"]["step"], 0)
        self.assertEqual(store.items["Hvala"]["legacy"]["right"], 6)
        self.assertTrue(sched.is_due(BY["Hvala"]))
        backup = self.path.replace(".json", ".v1-backup.json")
        with open(backup, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh), legacy)
        before = open(self.path, encoding="utf-8").read()
        store2 = Store(self.path, clock=self.clock)
        self.assertEqual(store2.notice, "")
        self.assertEqual(open(self.path, encoding="utf-8").read(), before)
        with open(backup, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh), legacy)
        s = Session(Scheduler(store2), WORDS, rng=random.Random(2))
        self.assertEqual({w["hr"] for w in s.reviews}, {"Hvala", "Pivo"})

    def test_interrupted_upgrade_reruns_without_clobbering_backup(self):
        legacy = {"Hvala": {"level": 2, "right": 2, "wrong": 0}}
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(legacy, fh)
        backup = self.path.replace(".json", ".v1-backup.json")
        with open(backup, "w", encoding="utf-8") as fh:
            json.dump({"original": True}, fh)
        Store(self.path, clock=self.clock)
        with open(backup, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh), {"original": True})

    def test_unreadable_file_is_kept_aside(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        store, _ = fresh(self.tmp, self.clock)
        self.assertEqual(store.items, {})
        self.assertTrue(any("unreadable" in f for f in os.listdir(self.tmp)))


class Scheduling(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.clock = Clock("2026-12-01")
        self.store, self.sched = fresh(self.tmp, self.clock)
        self.w = BY["Hvala"]

    def test_phrase_becomes_due_on_a_later_day(self):
        s = self.sched
        s.recall(self.w, "unaided")
        self.assertFalse(s.is_due(self.w))
        self.assertEqual(s.due_date(self.w), dt.date(2026, 12, 2))
        self.clock.advance(1)
        self.assertTrue(s.is_due(self.w))
        self.assertIn(self.w, Session(s, WORDS, rng=random.Random(0)).reviews)
        s.recall(self.w, "unaided")
        self.assertEqual((s.step(self.w), s.due_date(self.w)), (1, dt.date(2026, 12, 5)))
        self.clock.advance(3)
        s.recall(self.w, "unaided")
        self.assertEqual((s.step(self.w), s.due_date(self.w)), (2, dt.date(2026, 12, 12)))
        self.clock.advance(7)
        s.recall(self.w, "unaided")
        self.assertEqual(s.status(self.w), "mastered")
        self.assertEqual(s.due_date(self.w), dt.date(2026, 12, 26))

    def test_same_day_repeats_do_not_count(self):
        s = self.sched
        s.recall(self.w, "unaided")
        self.clock.advance(1)
        s.recall(self.w, "unaided")
        self.assertFalse(s.recall(self.w, "unaided"))
        s.recall(self.w, "unaided")
        self.assertEqual(s.step(self.w), 1)
        self.assertEqual(self.store.items["Hvala"]["unaided"], 2)

    def test_hint_and_miss(self):
        s = self.sched
        s.recall(self.w, "unaided")
        self.clock.advance(1)
        s.recall(self.w, "unaided")
        self.clock.advance(3)
        s.recall(self.w, "hinted")
        self.assertEqual((s.step(self.w), s.due_date(self.w)), (1, dt.date(2026, 12, 6)))
        self.clock.advance(1)
        s.recall(self.w, "wrong")
        self.assertEqual((s.step(self.w), s.due_date(self.w)), (0, dt.date(2026, 12, 7)))
        self.assertEqual(self.store.items["Hvala"]["lapses"], 1)

    def test_recognition_never_raises_step(self):
        s = self.sched
        for _ in range(10):
            s.recognition(self.w, True)
        self.assertEqual(s.step(self.w), 0)
        self.assertEqual(s.mastered(WORDS), 0)


class GuidedSession(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.clock = Clock()
        self.store, self.sched = fresh(self.tmp, self.clock)

    def test_missed_phrase_returns_after_a_few_questions(self):
        s = Session(self.sched, WORDS, rng=random.Random(3))
        while s.current()["kind"] == "teach":
            s.advance()
        missed = s.current()["word"]
        res = s.answer("completely wrong")
        self.assertFalse(res.correct)
        s.advance()
        gap = 0
        while s.current()["word"] is not missed:
            if s.current()["kind"] != "teach":
                gap += 1
            answer_correctly(s)
        self.assertGreaterEqual(gap, 2)
        self.assertEqual(s.current().get("retry"), 1)
        s.answer(missed["hr"])
        e = self.store.items[missed["hr"]]
        self.assertEqual((e["lapses"], e["unaided"], e["step"]), (1, 0, 0))
        s.advance()
        while s.phase == "main":
            answer_correctly(s)
        self.assertIn(missed, s.final_items)
        while s.phase != "done":
            answer_correctly(s)
        info = s.summary()
        self.assertIn(missed, info["again"])
        self.assertNotIn(missed, info["recalled"])

    def test_final_check_miss_brings_it_back_tomorrow(self):
        w = BY["Pivo"]
        self.sched.recall(w, "unaided")
        self.clock.advance(1)
        s = Session(self.sched, WORDS, max_new=0, rng=random.Random(4))
        self.assertEqual(s.reviews, [w])
        s.answer("pivo", hinted=True)
        s.advance()
        self.assertEqual(s.phase, "final")
        self.assertIn(w, s.final_items)
        s.answer("vino")
        self.assertEqual(self.sched.due_date(w), self.clock() + dt.timedelta(days=1))

    def test_review_load_limits_new_phrases(self):
        for w in WORDS[:20]:
            self.sched.recall(w, "unaided")
        self.clock.advance(1)
        s = Session(self.sched, WORDS, rng=random.Random(5))
        self.assertEqual((len(s.reviews), len(s.new)), (12, 0))


class Scenarios(unittest.TestCase):
    def test_every_line_maps_to_a_phrase_and_its_answers_grade_correct(self):
        for sc in SCENARIOS:
            for line in sc["lines"]:
                w = BY[line["phrase"]]
                for a in [w["hr"], *line.get("accept", [])]:
                    self.assertTrue(grade(a, w, WORDS, extra=line.get("accept", ())).correct, (sc["id"], a))

    def test_scenario_answers_feed_the_schedule(self):
        tmp = tempfile.mkdtemp()
        store, sched = fresh(tmp, Clock())
        run = learning.ScenarioRun(sched, WORDS, SCENARIOS[0])
        run.answer("Stol za dvoje, molim")
        run.advance()
        run.answer("meni molim")
        self.assertEqual([o for _, o in run.results], ["unaided", "wrong"])
        self.assertTrue(sched.introduced(BY["Jelovnik"]))


if __name__ == "__main__":
    unittest.main()
