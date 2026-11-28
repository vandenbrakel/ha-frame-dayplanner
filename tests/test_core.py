import json
import sys
import tempfile
import unittest
from datetime import date, datetime, time

from PIL import Image
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "frame_dayplanner"))

from app import puzzles  # noqa: E402
from app.config import load_config, parse_days, parse_layout  # noqa: E402
from app.events import events_for_day  # noqa: E402

TZ = ZoneInfo("Europe/Amsterdam")


def cfg_with(**opts):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(opts, f)
    return load_config(Path(f.name))


class ConfigTests(unittest.TestCase):
    def test_days(self):
        self.assertEqual(parse_days("mon-fri"), {0, 1, 2, 3, 4})
        self.assertEqual(parse_days("za,zo"), {5, 6})
        self.assertEqual(parse_days("fri-mon"), {4, 5, 6, 0})
        self.assertEqual(parse_days("daily"), set(range(7)))

    def test_schedule_window(self):
        cfg = cfg_with(schedule=[{"days": "mon-fri", "start": "07:00", "end": "08:30"},
                                 {"days": "sat", "start": "22:00", "end": "01:00"}])
        w, night = cfg.schedule
        self.assertTrue(w.contains(0, time(7, 0)))
        self.assertFalse(w.contains(0, time(8, 30)))
        self.assertFalse(w.contains(5, time(7, 30)))
        self.assertTrue(night.contains(5, time(23, 0)))
        self.assertTrue(night.contains(6, time(0, 30)))  # sunday after midnight

    def test_layout(self):
        cols = parse_layout([{"width": 80, "modules": "day, clock:3, sum | word"}])
        self.assertEqual(cols[0].rows, [[("day", None)], [("clock", 3.0)], [("sum", None), ("word", None)]])


class PuzzleTests(unittest.TestCase):
    def test_sounds_and_pattern(self):
        self.assertEqual(puzzles.sounds("boom"), ["b", "oo", "m"])
        self.assertEqual(puzzles.pattern("vis"), "mkm")
        self.assertEqual(puzzles.pattern("slak"), "mmkm")
        self.assertEqual(puzzles.pattern("kast"), "mkmm")
        self.assertEqual(puzzles.pattern("lach"), "mkm")

    def test_word_filters(self):
        cfg = cfg_with(word_patterns="mkm", word_max_letters=3, word_digraphs=False)
        for i in range(50):
            w = puzzles.pick_word(cfg, str(i))
            self.assertEqual(puzzles.pattern(w), "mkm")
            self.assertLessEqual(len(w), 3)
            self.assertTrue(all(len(s) == 1 for s in puzzles.sounds(w)), w)

    def test_word_list_is_klankzuiver_shaped(self):
        for w in puzzles.WORDS_NL:
            self.assertFalse(w[-1] in "dbgvz", f"{w} ends with a devoiced letter")

    def test_sums_within_bounds(self):
        cfg = cfg_with(sum_operations="+,-", sum_max=10, sum_terms=3)
        for i in range(300):
            s = puzzles.make_sum(cfg, str(i))
            expr = s.split("=")[0]
            nums = [int(x) for x in expr.replace("+", " ").replace("-", " ").split()]
            self.assertTrue(all(0 <= n <= 10 for n in nums), s)
            self.assertTrue(0 <= eval(expr) <= 10, s)

    def test_sums_never_use_zero(self):
        for opts in ({}, {"sum_operations": "+,-", "sum_terms": 3, "sum_max": 20}, {"sum_operations": "x,:"},
                     {"sum_operations": "-", "sum_max": 5}):
            cfg = cfg_with(**opts)
            for i in range(500):
                expr = puzzles.make_sum(cfg, str(i)).split("=")[0]
                nums = [int(x) for x in expr.replace("+", " ").replace("-", " ").replace("x", " ").replace(":", " ").split()]
                self.assertNotIn(0, nums, expr)

    def test_sum_stable_per_day(self):
        cfg = cfg_with()
        now = datetime(2026, 11, 16, 8, 0, tzinfo=TZ)
        later = now.replace(hour=9, minute=59)
        self.assertEqual(puzzles.make_sum(cfg, puzzles.seed_for(now, "daily")),
                         puzzles.make_sum(cfg, puzzles.seed_for(later, "daily")))


class EventTests(unittest.TestCase):
    def test_sources(self):
        cfg = cfg_with(
            events=[{"title": "Zwemdag", "when": "mon", "highlight": True},
                    {"title": "Oma", "when": "12-24"},
                    {"title": "Vakantie", "when": "2026-12-19..2027-01-03"}],
            calendar_exclude_words=["werk"],
            calendar_icon_rules=["voetbal=mdi:soccer"],
        )
        cal = [{"summary": "Voetbal training", "start": {"dateTime": "2026-12-24T15:00:00+01:00"},
                "end": {"dateTime": "2026-12-24T16:00:00+01:00"}},
               {"summary": "Werk overleg", "start": {"date": "2026-12-24"}, "end": {"date": "2026-12-25"}}]
        titles = [e.title for e in events_for_day(cfg, date(2026, 12, 24), TZ, cal)]
        self.assertIn("Oma", titles)
        self.assertIn("Vakantie", titles)
        self.assertIn("Voetbal training", titles)
        self.assertNotIn("Werk overleg", titles)
        evs = events_for_day(cfg, date(2026, 12, 24), TZ, cal)
        self.assertEqual(next(e for e in evs if e.title == "Voetbal training").icon, "mdi:soccer")
        # christmas + sinterklaas
        self.assertTrue(any(e.source == "holiday" for e in events_for_day(cfg, date(2026, 12, 25), TZ, [])))
        self.assertIn("Sinterklaas", [e.title for e in events_for_day(cfg, date(2026, 12, 5), TZ, [])])
        self.assertIn("Zwemdag", [e.title for e in events_for_day(cfg, date(2026, 11, 16), TZ, [])])


class MonthlyAndValidationTests(unittest.TestCase):
    def _days(self, when, y=2026, m=11):
        import calendar

        from app.config import EventRule
        from app.events import rule_matches

        return [d for d in range(1, calendar.monthrange(y, m)[1] + 1) if rule_matches(EventRule("x", when), date(y, m, d))]

    def test_repeat_types(self):
        self.assertEqual(self._days("mon"), [2, 9, 16, 23, 30])         # weekly
        self.assertEqual(self._days("monthly 15"), [15])                 # monthly, day
        self.assertEqual(self._days("monthly 31"), [30])                 # last day of a 30-day month
        self.assertEqual(self._days("monthly 31", 2026, 2), [28])
        self.assertEqual(self._days("monthly 1st wed"), [4])             # monthly, nth weekday
        self.assertEqual(self._days("monthly last fri"), [27])
        self.assertEqual(self._days("maandelijks laatste zo"), [29])
        self.assertEqual(self._days("11-11"), [11])                      # yearly
        self.assertEqual(self._days("2026-11-20"), [20])                 # once
        self.assertEqual(self._days("2026-11-28..2026-12-02"), [28, 29, 30])

    def test_strict_validation(self):
        from app.config import build_config

        for bad in ("monthly 32", "monthly 5th wed", "funday", "2026-02-30", "13-01"):
            with self.assertRaises(ValueError, msg=bad):
                build_config({"events": [{"title": "x", "when": bad}]}, strict=True)
        with self.assertRaises(ValueError):
            build_config({"schedule": [{"days": "mon-xyz", "start": "07:00", "end": "08:00"}]}, strict=True)
        build_config({"events": [{"title": "x", "when": "monthly 2 di; 12-24"}]}, strict=True)


class EventWindowTests(unittest.TestCase):
    def _ctrl(self, **opts):
        import tempfile as _t
        import os

        os.environ.setdefault("DATA_DIR", _t.mkdtemp())
        from app.config import build_config
        from app.controller import Controller
        from app.ha import HAClient

        ha = HAClient()
        ha.token = ""
        return Controller(build_config(opts), ha, TZ)

    def test_events_overrule_schedule(self):
        ev = [{"title": "Zwemles", "when": "mon", "start": "14:00", "end": "15:00", "leave_before": 45,
               "countdown": False}]
        sched = [{"days": "mon-fri", "start": "07:00", "end": "08:30"}]
        c = self._ctrl(schedule=sched, events=ev)
        at = lambda h, m: datetime(2026, 11, 16, h, m, tzinfo=TZ)  # noqa: E731  monday
        self.assertEqual(c.desired(at(7, 30)), (True, "schedule"))
        self.assertEqual(c.desired(at(12, 44)), (False, ""))
        self.assertEqual(c.desired(at(12, 45)), (True, "event"))   # 14:00 - 45 leave - 30 prep
        self.assertEqual(c.desired(at(14, 59)), (True, "event"))
        self.assertEqual(c.desired(at(15, 0)), (False, ""))
        self.assertEqual(c.event_window(at(13, 0)), "Zwemles")
        # tuesday: no event
        self.assertEqual(c.desired(datetime(2026, 11, 17, 13, 0, tzinfo=TZ)), (False, ""))
        # a countdown ring longer than the prep time switches the planner on at the start of the ring
        ev[0].update(countdown=True, countdown_minutes=60)                    # ring 12:15-13:15
        c = self._ctrl(schedule=sched, events=ev)
        self.assertEqual(c.desired(at(12, 14)), (False, ""))
        self.assertEqual(c.desired(at(12, 15)), (True, "event"))

    def test_simulated_test_time(self):
        from unittest import mock

        c = self._ctrl(schedule=[])
        real = datetime(2026, 11, 15, 23, 28, 41, tzinfo=TZ)
        with mock.patch.object(type(c), "now", lambda self: real):
            at = c.parse_at("07:00")
            self.assertEqual(at, datetime(2026, 11, 16, 7, 0, tzinfo=TZ))        # next occurrence
            self.assertEqual(c.parse_at("23:50"), datetime(2026, 11, 15, 23, 50, tzinfo=TZ))
            self.assertEqual(c.parse_at("2026-11-20T16:30"), datetime(2026, 11, 20, 16, 30, tzinfo=TZ))
            self.assertIsNone(c.parse_at(""))
            c.start_test(10, at)
            shown = c.display_now()
            self.assertEqual((shown.day, shown.hour, shown.minute), (16, 7, 0))
            self.assertEqual(shown.second, 41)                                    # minutes flip with real time
            self.assertTrue(c.status_dict()["simulated"].startswith("2026-11-16T07:00"))
            c.stop()
            self.assertEqual(c.display_now(), real)

    def test_simulation_keeps_weather_memory(self):
        from app.config import build_config
        from app.ha import HAClient
        from app.planner import Planner

        cfg = build_config({"weather_entity": "weather.x"})
        p = Planner(HAClient())
        p._current = {"state": "sunny", "attributes": {"temperature": 9}}
        today = datetime(2026, 11, 15, 10, 0, tzinfo=TZ)
        p._weather_periods(cfg, today, {"periods": ["a", "b", "c", "d"]})
        memo = dict(p._weather_memo)
        p._weather_periods(cfg, datetime(2026, 11, 16, 7, 0, tzinfo=TZ), {"periods": ["a", "b", "c", "d"]}, simulated=True)
        self.assertEqual(p._weather_memo, memo)

    def test_setting_off_and_prep_time(self):
        ev = [{"title": "Voetbal", "when": "mon", "start": "17:00", "end": "18:00"}]
        at = lambda h, m: datetime(2026, 11, 16, h, m, tzinfo=TZ)  # noqa: E731
        self.assertEqual(self._ctrl(events=ev, schedule=[], schedule_events=False).desired(at(17, 30)), (False, ""))
        c = self._ctrl(events=ev, schedule=[], schedule_event_minutes=10)
        self.assertEqual(c.desired(at(16, 49)), (False, ""))
        self.assertEqual(c.desired(at(16, 50)), (True, "event"))
        # events without time never switch it on
        c = self._ctrl(events=[{"title": "Oma jarig", "when": "mon"}], schedule=[])
        self.assertEqual(c.desired(at(12, 0)), (False, ""))


class SlotAndHiddenTests(unittest.TestCase):
    def _render(self, now, **opts):
        from app.ha import HAClient
        from app.planner import Planner
        from app.render.engine import render

        cfg = cfg_with(resolution="1080p", **opts)
        planner = Planner(HAClient())
        ctx = planner.build(cfg, now)
        with self.assertNoLogs(level="ERROR"):
            img = render(ctx)
        return ctx, img

    def test_slots_today_only_on_configured_days(self):
        slot = [{"label": "Naar school", "days": "mon-fri", "start": "08:15", "end": "08:25"}]
        ctx, _ = self._render(datetime(2026, 11, 16, 8, 2, tzinfo=TZ), clock_slots=slot)  # monday
        self.assertEqual(ctx.slots[0].title, "Naar school")
        self.assertEqual(ctx.slots[0].start.hour, 8)
        ctx, _ = self._render(datetime(2026, 11, 14, 8, 2, tzinfo=TZ), clock_slots=slot)  # saturday
        self.assertEqual([s.start.date().weekday() for s in ctx.slots], [])  # sat: none, sun: none

    def test_old_formats_are_migrated(self):
        from app.config import migrate_options

        old = {"clock_slots": [{"label": "Naar school", "days": "mon-fri", "start": "08:00", "end": "08:30",
                                "icon": "mdi:school"}],
               "events": [{"title": "Zwemles", "when": "mon"},
                          {"title": "Gym", "when": "tue", "start": "08:10", "end": "08:25", "show": "list,countdown"},
                          {"title": "Zwemdag", "when": "wed", "start": "14:00", "leave_before": 45}]}
        new = migrate_options(old)
        self.assertEqual(new["clock_slots"], [])
        ev = {e["title"]: e for e in new["events"]}
        self.assertEqual(ev["Zwemles"], {"title": "Zwemles", "when": "mon"})                    # untouched
        # old slot 08:00-08:30 = counting down to 08:30 -> start 08:30 with a 30 minute ring, only on the clock
        self.assertEqual(ev["Naar school"], {"title": "Naar school", "when": "mon-fri", "start": "08:30",
                                             "icon": "mdi:school", "color": "#e0453a", "show": "none",
                                             "countdown": True, "countdown_minutes": 30})
        self.assertEqual((ev["Gym"]["start"], ev["Gym"]["countdown_minutes"], ev["Gym"]["show"]), ("08:25", 15, "list"))
        # leave_before used to draw a ring from leaving until the start: same length, now ending at leaving
        self.assertEqual((ev["Zwemdag"]["countdown"], ev["Zwemdag"]["countdown_minutes"]), (True, 45))
        self.assertEqual(migrate_options(new), new)  # nothing left to move
        # 'only on the clock' saved as an empty string (0.15.0) becomes 'none', so the form keeps it
        empty = {"events": [{"title": "School", "when": "mon", "countdown": True, "show": ""}]}
        self.assertEqual(migrate_options(empty)["events"][0]["show"], "none")
        from app.config import parse_show
        self.assertEqual(parse_show("none"), frozenset())
        self.assertEqual(parse_show("week"), frozenset({"week"}))
        cfg = cfg_with(**old)
        self.assertEqual([r.show for r in cfg.events if r.title == "Naar school"], [frozenset()])

    def test_countdown_ring_ends_at_leave_time_or_start(self):
        from app.config import build_config

        events = [
            {"title": "School", "when": "mon", "icon": "mdi:school", "start": "08:30", "end": "14:00",
             "leave_before": 10, "countdown": True, "countdown_minutes": 20, "show": ""},
            {"title": "Gym", "when": "mon", "icon": "mdi:basketball", "start": "09:00", "countdown": True},
            {"title": "Oma", "when": "mon", "icon": "mdi:account", "start": "10:00", "show": "week"},
            {"title": "Fruit", "when": "mon", "icon": "mdi:food-apple"},
        ]
        ctx, _ = self._render(datetime(2026, 11, 16, 7, 45, tzinfo=TZ), events=events, holidays_country="")
        from app.render.modules import EventsModule
        self.assertEqual([e.title for e in EventsModule()._visible(ctx)], ["Fruit", "Gym"])  # School: show ""
        self.assertEqual(sorted(i for i, _c in ctx.week_icons[0]), ["mdi:account", "mdi:basketball", "mdi:food-apple"])
        today = {s.ref.title: s for s in ctx.slots if s.day == date(2026, 11, 16)}
        self.assertEqual(set(today), {"School", "Gym"})                       # Oma: no ring
        school, gym = today["School"], today["Gym"]
        self.assertEqual((school.start.time(), school.end.time()), (time(8, 0), time(8, 20)))   # leave 08:20
        self.assertEqual(school.title, "School: vertrekken")
        self.assertEqual((gym.start.time(), gym.end.time()), (time(8, 30), time(9, 0)))        # default 30, start
        self.assertEqual(gym.title, "Gym")
        with self.assertRaises(ValueError):
            build_config({"events": [{"title": "X", "when": "mon", "show": "clock"}]}, strict=True)
        with self.assertRaises(ValueError):
            build_config({"events": [{"title": "X", "when": "mon", "countdown_minutes": 90}]}, strict=True)

    def test_countdown_band_only_paints_the_real_range(self):
        from app.events import Event
        from app.render.modules import ClockModule

        at = lambda h, m: datetime(2026, 11, 16, h, m, tzinfo=TZ)  # noqa: E731
        slot = Event("School", date(2026, 11, 16), icon="mdi:school", start=at(8, 0), end=at(8, 30), source="slot")
        ctx, _ = self._render(at(7, 45))
        arcs = []

        class Rec:
            def arc(self, bb, a0, a1, **kw):
                arcs.append((a0, a1))

            def ellipse(self, *a, **kw):
                pass
        ClockModule()._minute_band(Rec(), 0, 0, 100, slot, ctx)
        self.assertAlmostEqual(min(a for a, _ in arcs), -90)          # minute 0 (8:00), not 45 (now)
        self.assertLess(max(b for _, b in arcs), 90.5)                 # up to minute 30

    def test_slot_states_render(self):
        slot = [{"label": "Naar school", "days": "daily", "start": "08:15", "end": "08:25"}]
        for hm in ((7, 0), (8, 2), (8, 15), (8, 20), (8, 30), (23, 50)):
            self._render(datetime(2026, 11, 16, *hm, tzinfo=TZ), clock_slots=slot)

    def test_band_visible_uses_24h_time(self):
        from app.render.modules import ClockModule
        from app.events import Event

        clock = ClockModule()
        ring = Event("Naar school", date(2026, 11, 16), start=datetime(2026, 11, 16, 8, 15, tzinfo=TZ),
                     end=datetime(2026, 11, 16, 8, 25, tzinfo=TZ), source="slot")
        at = lambda h, m: datetime(2026, 11, 16, h, m, tzinfo=TZ)  # noqa: E731
        self.assertFalse(clock._band_visible(ring, at(7, 24)))   # 60 minutes before the deadline (08:25)
        self.assertTrue(clock._band_visible(ring, at(7, 25)))
        self.assertTrue(clock._band_visible(ring, at(8, 24)))
        self.assertFalse(clock._band_visible(ring, at(8, 25)))
        self.assertFalse(clock._band_visible(ring, at(20, 15)))  # PM, not the 08:xx hour
        self.assertTrue(clock._in_half(ring, at(6, 0)))
        self.assertFalse(clock._in_half(ring, at(20, 0)))

    def test_week_strip_shows_upcoming_days(self):
        cfg_events = [{"title": "Gym", "when": "thu", "icon": "mdi:basketball"}]
        sunday = datetime(2026, 11, 15, 21, 0, tzinfo=TZ)
        ctx, _ = self._render(sunday, events=cfg_events)  # default: monday first
        self.assertEqual(ctx.week_days[0], date(2026, 11, 16))  # 'ma' = tomorrow
        self.assertEqual(ctx.week_days[2], date(2026, 11, 18))  # 'wo' = upcoming wednesday
        self.assertEqual(ctx.week_days[6], date(2026, 11, 15))  # 'zo' = today
        self.assertEqual(ctx.week_icons[3][0][0], "mdi:basketball")
        self.assertTrue(all(d >= sunday.date() for d in ctx.week_days))
        self.assertNotIn("candle", [i for icons in ctx.week_icons for i, _c in icons])  # no past Sint-Maarten
        ctx, _ = self._render(sunday, week_start="sunday")
        self.assertEqual(ctx.week_days[0], date(2026, 11, 15))
        self.assertEqual(ctx.week_days[1], date(2026, 11, 16))
        ctx, _ = self._render(datetime(2026, 11, 19, 8, 0, tzinfo=TZ), week_start="today")
        self.assertEqual(ctx.week_days[0], date(2026, 11, 19))
        self.assertEqual(ctx.week_days[6], date(2026, 11, 25))

    def test_letter_or_word_as_icon(self):
        from PIL import ImageDraw

        from app.render.canvas import draw_icon, icon_char, icon_text

        self.assertIsNotNone(icon_char("mdi:swim"))
        self.assertIsNotNone(icon_char("swim"))       # bare lower-case icon name still works
        self.assertIsNone(icon_char("GYM"))           # capitals = text
        self.assertIsNone(icon_char("A"))
        self.assertEqual(icon_text("text:swim"), "swim")
        for name in ("A", "GYM", "3", "text:swim"):
            img = Image.new("RGB", (200, 200), "white")
            self.assertTrue(draw_icon(ImageDraw.Draw(img), name, (100, 100), 120, "black"))
            self.assertIsNotNone(img.convert("L").point(lambda v: 255 if v < 128 else 0).getbbox(), name)
        events = [{"title": "Gym", "when": "mon", "icon": "GYM"}, {"title": "Juf Anna", "when": "mon", "icon": "A"}]
        self._render(datetime(2026, 11, 16, 8, 5, tzinfo=TZ), events=events,
                     clock_slots=[{"label": "School", "days": "mon", "start": "08:15", "end": "08:25", "icon": "S"}])

    def test_emoji_icons_and_search(self):
        from PIL import ImageDraw

        from app.render.canvas import draw_icon, emoji_value
        from app.web import search_icons

        self.assertEqual(emoji_value("🐒"), "🐒")
        self.assertIsNone(emoji_value("mdi:swim"))
        self.assertIsNone(emoji_value("A"))
        img = Image.new("RGB", (200, 200), "white")
        self.assertTrue(draw_icon(ImageDraw.Draw(img), "🐒", (100, 100), 120, "black"))
        colours = img.getcolors(maxcolors=1 << 16)
        self.assertGreater(len(colours), 20)  # drawn in colour, not as a single-colour glyph
        self.assertEqual(search_icons("aap")[0]["v"], "🐒")          # Dutch name
        self.assertIn("🐵", [r["v"] for r in search_icons("monkey")])
        self.assertIn("mdi:swim", [r["v"] for r in search_icons("swim")])
        events = [{"title": "Dierentuin", "when": "mon", "icon": "🐒", "start": "10:00", "end": "12:00"}]
        self._render(datetime(2026, 11, 16, 8, 5, tzinfo=TZ), events=events, hidden_icons="🐒, mdi:owl")

    def test_leave_before(self):
        from app.config import build_config
        from app.events import events_for_day

        cfg = build_config({"events": [{"title": "Zwemles", "when": "mon", "start": "14:00", "end": "15:00",
                                        "leave_before": 45}]}, strict=True)
        ev = events_for_day(cfg, date(2026, 11, 16), TZ, [])[0]
        self.assertEqual(ev.leave, datetime(2026, 11, 16, 13, 15, tzinfo=TZ))
        with self.assertRaises(ValueError):
            build_config({"events": [{"title": "x", "when": "mon", "start": "14:00", "leave_before": 999}]}, strict=True)
        # renders before, during and after the lead-in, and when only the lead-in is in this half of the day
        for hm in ((11, 0), (13, 20), (13, 59), (14, 30)):
            self._render(datetime(2026, 11, 16, *hm, tzinfo=TZ), events=[
                {"title": "Zwemles", "when": "mon", "start": "14:00", "end": "15:00", "leave_before": 45},
                {"title": "Lunch", "when": "mon", "start": "12:10", "end": "12:40", "leave_before": 30}])

    def test_leave_before_ring_and_label(self):
        events = [{"title": "Zwemles", "when": "mon", "start": "14:00", "end": "15:00", "leave_before": 45,
                   "countdown": True, "countdown_minutes": 30}]
        ctx, _ = self._render(datetime(2026, 11, 16, 13, 0, tzinfo=TZ), events=events, clock_slots=[])
        self.assertEqual(len(ctx.slots), 1)
        ring = ctx.slots[0]
        self.assertEqual((ring.start.time(), ring.end.time()), (time(12, 45), time(13, 15)))  # ends at leaving
        self.assertEqual(ring.title, "Zwemles: vertrekken")
        self.assertIs(ring.ref, ctx.events[0])
        # without the countdown setting: leave time only, no ring
        events[0]["countdown"] = False
        ctx, _ = self._render(datetime(2026, 11, 16, 13, 0, tzinfo=TZ), events=events, clock_slots=[])
        self.assertEqual(ctx.slots, [])
        self.assertEqual(ctx.events[0].leave.time(), time(13, 15))

    def test_textured_themes(self):
        from app.render.canvas import THEMES, contrast
        from app.render.modules import day_color

        for theme in ("paper-texture", "kraft", "chalkboard"):
            ctx, img = self._render(datetime(2026, 11, 15, 8, 5, tzinfo=TZ), theme=theme)
            self.assertEqual(img.size, (1080, 1920))
            # textured: the background is not one flat colour any more
            corner = img.crop((0, 0, 200, 200)).convert("L")
            self.assertGreater(len(corner.getcolors(maxcolors=4096) or []), 10, theme)
            # stable: same frame twice (texture is seeded, not random per render)
            _, again = self._render(datetime(2026, 11, 15, 8, 5, tzinfo=TZ), theme=theme)
            self.assertEqual(img.tobytes(), again.tobytes())
        # weekend tiles stay visible on dark backgrounds
        for theme in ("dark", "chalkboard"):
            ctx, _ = self._render(datetime(2026, 11, 15, 8, 5, tzinfo=TZ), theme=theme)
            self.assertGreaterEqual(contrast(day_color(ctx, 6), THEMES[theme]["bg"]), 1.6)

    def test_event_drawn_once(self):
        """While its countdown band is on the clock the event is not also on the hour ring."""
        from unittest import mock

        from app.render.modules import ClockModule

        events = [{"title": "TEST", "when": "sun", "start": "23:35", "leave_before": 20, "countdown": True,
                   "countdown_minutes": 20}]                                 # ring 22:55-23:15
        drawn = []
        orig = ClockModule._hour_arcs

        def render(h, m):
            drawn.clear()
            with mock.patch.object(ClockModule, "_hour_arcs", lambda self, d, cx, cy, r, o, items, ctx:
                                   (drawn.append([i.title for i in items]), orig(self, d, cx, cy, r, o, items, ctx))):
                return self._render(datetime(2026, 11, 15, h, m, tzinfo=TZ), events=events, clock_slots=[])[0]
        render(23, 6)
        self.assertEqual(drawn, [])            # counting down: only the band
        render(23, 20)
        self.assertEqual(drawn, [["TEST"]])    # after leaving: the event itself on the hour ring

    def test_time_left_colours(self):
        from app.render.canvas import hex_to_rgb
        from app.render.modules import TIME_LEFT, time_left_color

        green, orange, red, purple = (hex_to_rgb(c) for _m, c in TIME_LEFT)
        self.assertEqual(time_left_color(25), green)     # 8:05 for 8:30
        self.assertEqual(time_left_color(12.5), orange)  # 8:17:30
        self.assertEqual(time_left_color(7.5), red)      # 8:22:30
        self.assertEqual(time_left_color(1), purple)     # 8:29
        # in between: blended, not muddy (stays saturated)
        import colorsys
        r, g, b = (v / 255 for v in time_left_color(15))
        self.assertGreater(colorsys.rgb_to_hls(r, g, b)[2], 0.5)

    def test_short_rings_start_green(self):
        from app.render.canvas import hex_to_rgb
        from app.render.modules import TIME_LEFT, ring_color, time_left_color

        green, orange, red, purple = (hex_to_rgb(c) for _m, c in TIME_LEFT)
        for ring in (5, 10, 15):                       # whole scale stretched over the ring
            self.assertEqual(ring_color(ring, ring), green, ring)
            self.assertEqual(ring_color(ring * 12.5 / 20, ring), orange, ring)
            self.assertEqual(ring_color(ring * 7.5 / 20, ring), red, ring)
            self.assertEqual(ring_color(0.1, ring), purple, ring)
        for ring in (20, 30, 60):                      # long rings: minutes as they are
            for left in (25, 12.5, 7.5, 1):
                self.assertEqual(ring_color(left, ring), time_left_color(left))

    def test_outer_ring_only_within_the_hour(self):
        from app.events import Event
        from app.render.modules import ClockModule

        clock = ClockModule()
        at = lambda h, m: datetime(2026, 11, 16, h, m, tzinfo=TZ)  # noqa: E731
        voetbal = Event("Voetbal", date(2026, 11, 16), start=at(17, 0), end=at(18, 0))
        zwem = Event("Zwemles", date(2026, 11, 16), start=at(14, 0), end=at(15, 0), leave=at(13, 15))
        ctx, _ = self._render(at(15, 59))
        self.assertFalse(clock._soon(voetbal, ctx))           # 61 min before
        ctx.now = at(16, 0)
        self.assertTrue(clock._soon(voetbal, ctx))            # 60 min before
        ctx.now = at(17, 30)
        self.assertTrue(clock._soon(voetbal, ctx))            # running
        ctx.now = at(12, 45)                                   # long prep: screen is on, ring not yet
        self.assertFalse(clock._soon(zwem, ctx))
        ctx.now = at(13, 0)                                    # always 60 minutes before the start
        self.assertTrue(clock._soon(zwem, ctx))

    def test_readable_text(self):
        from app.render.canvas import readable_on

        self.assertEqual(readable_on("#f2c230"), "#2b2622")  # yellow -> dark text
        self.assertEqual(readable_on("#2f6fd6"), "#ffffff")  # blue -> white text
        self.assertEqual(readable_on("#3a3a3a"), "#ffffff")

    def test_daily_forecast_is_used(self):
        from app.ha import HAClient
        from app.planner import Planner

        cfg = cfg_with(weather_entity="weather.buienradar")
        p = Planner(HAClient())
        p._forecast = [{"datetime": "2026-11-16T00:00:00+01:00", "condition": "rainy", "temperature": 9},
                       {"datetime": "2026-11-17T00:00:00+01:00", "condition": "sunny", "temperature": 12}]
        periods = p._weather_periods(cfg, datetime(2026, 11, 16, 7, 0, tzinfo=TZ), {"periods": ["a", "b", "c", "d"]})
        self.assertEqual([x["condition"] for x in periods], ["rainy", "rainy", "rainy", "sunny"])  # night = 17th

    def test_night_weather(self):
        from app.ha import HAClient
        from app.planner import Planner
        from app.render.modules import NIGHT_ICONS, WEATHER_ICONS

        cfg = cfg_with(weather_entity="weather.forecast_home")
        p = Planner(HAClient())
        # hourly forecast: clear at 02:00 tonight, cloudy at 02:00 this morning (already running)
        p._forecast = [{"datetime": f"2026-11-{d}T{h:02d}:00:00+01:00", "condition": c, "temperature": t}
                       for d, h, c, t in ((16, 2, "cloudy", 3), (16, 9, "rainy", 6), (16, 14, "rainy", 8),
                                          (16, 19, "partlycloudy", 5), (17, 2, "sunny", 1))]
        labels = {"periods": ["ochtend", "middag", "avond", "nacht"]}
        evening = p._weather_periods(cfg, datetime(2026, 11, 16, 20, 0, tzinfo=TZ), labels)
        self.assertEqual([x["label"] for x in evening], ["ochtend", "middag", "avond", "nacht"])
        night = evening[3]
        self.assertEqual((night["condition"], night["temperature"], night["night"]), ("sunny", 1, True))
        self.assertFalse(night["past"] or night["current"])                  # tonight, still to come
        early = p._weather_periods(cfg, datetime(2026, 11, 16, 3, 0, tzinfo=TZ), labels)[3]
        self.assertTrue(early["current"])                                      # 03:00: this night
        # on the planner: moon instead of sun, moon behind a cloud for partly cloudy
        self.assertEqual(NIGHT_ICONS["sunny"], WEATHER_ICONS["clear-night"])
        self.assertEqual(NIGHT_ICONS["partlycloudy"][0], "weather-night-partly-cloudy")
        self._render(datetime(2026, 11, 16, 20, 0, tzinfo=TZ), weather_entity="weather.forecast_home")
        # setting off: three sections as before
        off = p._weather_periods(cfg_with(weather_entity="weather.x", weather_night=False),
                                 datetime(2026, 11, 16, 20, 0, tzinfo=TZ), labels)
        self.assertEqual(len(off), 3)

    def test_history_uses_last_updated(self):
        from app.ha import HAClient
        from app.planner import Planner

        p = Planner(HAClient())
        # cloudy all day: last_changed stays at midnight, only last_updated moves
        p._history = [
            {"state": "cloudy", "attributes": {"temperature": 4}, "last_changed": "2026-11-15T00:00:00+01:00",
             "last_updated": "2026-11-15T00:00:00+01:00"},
            {"state": "cloudy", "attributes": {"temperature": 7}, "last_changed": "2026-11-15T00:00:00+01:00",
             "last_updated": "2026-11-15T08:50:00+01:00"},
            {"state": "cloudy", "attributes": {"temperature": 10}, "last_changed": "2026-11-15T00:00:00+01:00",
             "last_updated": "2026-11-15T13:55:00+01:00"},
            {"state": "cloudy", "attributes": {"temperature": 8}, "last_changed": "2026-11-15T00:00:00+01:00",
             "last_updated": "2026-11-15T20:00:00+01:00"},
        ]
        now = datetime(2026, 11, 15, 21, 0, tzinfo=TZ)
        self.assertEqual(p._from_history(now, 9)["temperature"], 7)
        self.assertEqual(p._from_history(now, 14)["temperature"], 10)

    def test_hidden_figure_stays_out_of_elements(self):
        from PIL import ImageChops, ImageDraw

        from app.render.canvas import THEMES

        for theme in ("paper", "dark"):
            for day in range(15, 22):
                now = datetime(2026, 11, day, 8, 5, tzinfo=TZ)
                opts = dict(theme=theme, hidden_size=5,
                            clock_slots=[{"label": "School", "days": "daily", "start": "08:15", "end": "08:25"}])
                ctx, on = self._render(now, **opts)
                _, off = self._render(now, **dict(opts, hidden_enabled=False))
                box = ImageChops.difference(on, off).getbbox()
                self.assertIsNotNone(box, f"no figure drawn on day {day}")
                # everything under the figure must be plain background ...
                region = off.crop(box)
                bg = Image.new("RGB", region.size, THEMES[theme]["bg"])
                self.assertIsNone(ImageChops.difference(region, bg).point(lambda v: 255 if v > 4 else 0).getbbox(),
                                  f"figure covers an element on day {day} ({theme})")
                # ... and no figure pixel inside the clock circle
                changed = ImageChops.difference(on, off).convert("L").point(lambda v: 255 if v else 0)
                for shape, circle in ctx.blocked:
                    mask = Image.new("L", on.size, 0)
                    ImageDraw.Draw(mask).ellipse(circle, fill=255)
                    self.assertIsNone(ImageChops.multiply(changed, mask).getbbox(),
                                      f"figure inside the clock on day {day} ({theme})")

    def test_hidden_colour_follows_theme(self):
        from app.render.canvas import THEMES, hex_to_rgb
        from app.render.engine import hidden_color

        for theme in ("paper", "dark"):
            for value in ("", "#e0453a"):  # empty and the old default both follow the theme
                ctx, _ = self._render(datetime(2026, 11, 16, 8, 0, tzinfo=TZ), theme=theme, hidden_color=value)
                ink, bg, got = (hex_to_rgb(THEMES[theme]["ink"]), hex_to_rgb(THEMES[theme]["bg"]),
                                hidden_color(ctx))
                self.assertLess(sum(abs(a - b) for a, b in zip(got, ink)), sum(abs(a - b) for a, b in zip(got, bg)))
        ctx, _ = self._render(datetime(2026, 11, 16, 8, 0, tzinfo=TZ), hidden_color="#2f6fd6")
        self.assertEqual(hidden_color(ctx), "#2f6fd6")

    def test_hidden_same_spot_all_day_and_own_picture(self):
        from PIL import Image

        d = Path(tempfile.mkdtemp())
        Image.new("RGBA", (64, 64), (0, 200, 0, 255)).save(d / "fig.png")
        base = dict(hidden_image=str(d), hidden_size=8, clock_slots=[])
        _, a = self._render(datetime(2026, 11, 16, 8, 0, tzinfo=TZ), **base)
        _, b = self._render(datetime(2026, 11, 16, 8, 0, tzinfo=TZ), **base)
        _, off = self._render(datetime(2026, 11, 16, 8, 0, tzinfo=TZ), **dict(base, hidden_enabled=False))
        self.assertEqual(a.tobytes(), b.tobytes())
        self.assertNotEqual(a.tobytes(), off.tobytes())
        green = dict((c, n) for n, c in a.getcolors(maxcolors=1 << 24)).get((0, 200, 0), 0)
        self.assertGreater(green, 1000)  # the picture is drawn


if __name__ == "__main__":
    unittest.main()


class WakeTests(unittest.TestCase):
    def _tv(self, states, art=(False, True)):
        """FrameTV with a scripted power state; records what it did."""
        from unittest import mock

        from app.tv import FrameTV

        tv = FrameTV("192.168.1.50")
        calls, seq, art_seq = [], list(states), list(art)
        tv.power_state = lambda: (seq.pop(0) if len(seq) > 1 else seq[0], "A0:D7:F3:27:B0:B0")
        tv.send_wol = lambda mac: calls.append("wol")
        tv.power_key = lambda: calls.append("power")
        tv.reachable = lambda: True
        tv.art_mode_on = lambda: art_seq.pop(0) if len(art_seq) > 1 else art_seq[0]
        tv._call = lambda name, *a: calls.append(name)
        return tv, calls, mock.patch("app.tv.time.sleep", lambda s: None)

    def test_already_on_does_nothing(self):
        tv, calls, nosleep = self._tv(["on"])
        with nosleep:
            self.assertEqual(tv.wake(""), "already on")
        self.assertEqual(calls, [])

    def test_off_wakes_with_wol_then_art_mode(self):
        tv, calls, nosleep = self._tv(["off", "off", "on"])
        with nosleep:
            self.assertIn("woke up", tv.wake("A0:D7:F3:27:B0:B0", wait=0.5))
        self.assertEqual(calls[0], "wol")
        self.assertIn("set_artmode", calls)
        self.assertNotIn("power", calls)

    def test_standby_falls_back_to_power_key(self):
        tv, calls, nosleep = self._tv(["standby"], art=(True,))  # wake-on-LAN is ignored in standby

        def press():
            calls.append("power")
            tv.power_state = lambda: ("on", "A0:D7:F3:27:B0:B0")
        tv.power_key = press
        with nosleep:
            result = tv.wake("A0:D7:F3:27:B0:B0", wait=0.2)
        self.assertIn("power", calls)
        self.assertNotIn("set_artmode", calls)  # came up in art mode already
        self.assertIn("woke up", result)

    def test_magic_packet(self):
        from unittest import mock

        from app.tv import FrameTV

        sent = []
        with mock.patch("app.tv.socket.socket") as sock:
            sock.return_value.__enter__.return_value.sendto = lambda p, t: sent.append((p, t))
            FrameTV("192.168.200.49").send_wol("a0-d7-f3-27-b0-b0")
        packet = sent[0][0]
        self.assertEqual(packet[:6], b"\xff" * 6)
        self.assertEqual(packet[6:12], bytes.fromhex("a0d7f327b0b0"))
        self.assertEqual(len(packet), 102)
        self.assertIn(("192.168.200.255", 9), [t for _p, t in sent])
        with self.assertRaises(ValueError):
            FrameTV("x").send_wol("nope")

    def test_controller_wakes_at_most_three_times_per_window(self):
        import asyncio
        from unittest import mock

        from app import controller as ctl
        from app.ha import HAClient

        with tempfile.TemporaryDirectory() as d, mock.patch.object(ctl, "STATE_FILE", Path(d) / "state.json"):
            c = ctl.Controller(cfg_with(tv_host="192.168.1.50"), HAClient(), TZ)
            c.tv.power_state = lambda: ("standby", "A0:D7:F3:27:B0:B0")
            woke = []
            c.tv.wake = lambda mac: woke.append(mac) or "woke up"
            for _ in range(5):
                asyncio.run(c._wake_tv())
            self.assertEqual(woke, ["A0:D7:F3:27:B0:B0"] * 3)
            self.assertEqual(c.state["tv_mac"], "A0:D7:F3:27:B0:B0")
            c.cfg = cfg_with(tv_host="192.168.1.50", wake_tv=False)
            c._wake_tries = 0
            asyncio.run(c._wake_tv())
            self.assertEqual(len(woke), 3)  # setting off: never


class RotateTests(unittest.TestCase):
    def _controller(self, d, rotation="portrait", power="on", reports=True, **opts):
        from unittest import mock

        from app import controller as ctl
        from app.ha import HAClient

        patch = mock.patch.object(ctl, "STATE_FILE", Path(d) / "state.json")
        patch.start()
        self.addCleanup(patch.stop)
        c = ctl.Controller(cfg_with(tv_host="192.168.1.50", **opts), HAClient(), TZ)
        c.ROTATE_POLL = 0
        tv = {"rotation": rotation, "power": power, "held": []}
        c.tv.power_state = lambda: (tv["power"], "")
        c.tv.rotation = lambda: tv["rotation"] if reports else None

        def hold(key, seconds):
            tv["held"].append((key, seconds))
            tv["rotation"] = {"portrait": "landscape", "landscape": "portrait"}[tv["rotation"]]
        c.tv.hold_key = hold
        return c, tv

    def test_rotate_toggle_and_target(self):
        import asyncio

        with tempfile.TemporaryDirectory() as d:
            c, tv = self._controller(d)
            self.assertEqual(asyncio.run(c.rotate()), "Rotated to landscape")
            self.assertEqual(tv["held"], [("KEY_MULTI_VIEW", 3.0)])
            self.assertEqual(asyncio.run(c.rotate("landscape")), "Already landscape")  # no key press
            self.assertEqual(len(tv["held"]), 1)
            self.assertEqual(asyncio.run(c.rotate("portrait")), "Rotated to portrait")
            self.assertEqual(c.orientation, "portrait")
            self.assertIn("Unknown", asyncio.run(c.rotate("sideways")))
            tv["power"] = "standby"
            self.assertEqual(asyncio.run(c.rotate()), "TV is off, cannot rotate")

    def test_rotate_keeps_own_bookkeeping_when_tv_does_not_report(self):
        import asyncio

        with tempfile.TemporaryDirectory() as d:
            c, tv = self._controller(d, reports=False, rotate_key="KEY_HOME", rotate_hold_seconds=4)
            c.state["tv_orientation"] = "landscape"
            self.assertEqual(asyncio.run(c.rotate()), "Rotated (probably portrait)")
            self.assertEqual(tv["held"], [("KEY_HOME", 4.0)])
            self.assertEqual(asyncio.run(c.rotate("portrait")), "Already portrait")

    def test_auto_rotate_follows_art_mode(self):
        import asyncio

        with tempfile.TemporaryDirectory() as d:
            c, tv = self._controller(d, rotation="portrait", rotate_auto=True)
            art = {"on": True}
            c.tv.art_mode_on = lambda: art["on"]
            asyncio.run(c._auto_rotate())                 # art mode, already portrait
            self.assertEqual(tv["held"], [])
            art["on"] = False                             # watching TV -> landscape
            asyncio.run(c._auto_rotate())
            self.assertEqual(tv["rotation"], "landscape")
            asyncio.run(c._auto_rotate())                 # no change: nothing (manual rotation is respected)
            self.assertEqual(len(tv["held"]), 1)
            art["on"] = True                              # back to art -> portrait
            asyncio.run(c._auto_rotate())
            self.assertEqual(tv["rotation"], "portrait")


class MacTests(unittest.TestCase):
    def test_mac_is_learned_without_a_session(self):
        import asyncio
        from unittest import mock

        from app import controller as ctl
        from app.ha import HAClient

        with tempfile.TemporaryDirectory() as d, mock.patch.object(ctl, "STATE_FILE", Path(d) / "state.json"):
            c = ctl.Controller(cfg_with(tv_host="192.168.1.50"), HAClient(), TZ)
            asks = []
            c.tv.power_state = lambda: asks.append(1) or ("on", "A0:D7:F3:27:B0:B0")

            async def run():
                c._maybe_learn_mac()          # right after start
                await c._mac_task
                c._maybe_learn_mac()          # known now: no more asking
            asyncio.run(run())
            self.assertEqual(c.status_dict()["tv_mac"], "A0:D7:F3:27:B0:B0")
            self.assertEqual(len(asks), 1)
            c.reconfigure(cfg_with(tv_host="192.168.1.51"))  # other TV: forget
            self.assertIsNone(c.status_dict()["tv_mac"])
