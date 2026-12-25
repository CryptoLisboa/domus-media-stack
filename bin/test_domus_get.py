"""Release-name matching for domus-get. Run: python3 test_domus_get.py"""
import importlib.util
import os
import types
import unittest

_spec = importlib.util.spec_from_file_location(
    "domus_get", os.path.join(os.path.dirname(os.path.abspath(__file__)), "domus-get.py"))
get = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(get)


def tv(title):
    return get.match_release(title, "tv", ["Show"], [2017, 2018, 2019], 1)


def movie(title):
    return get.match_release(title, "movie", ["Title"], [2019, 2018, 2020], None)


class MatchRelease(unittest.TestCase):
    def test_whole_seasons(self):
        for title in ("Show S01 1080p BluRay x265", "Show.2018.S01.1080p", "Show Season 1 1080p",
                      "Show Season 1 720p", "Show (2018) Season 1 S01 (1080p BluRay x265 AAC 5.1)",
                      "Show Season 1 (S01) 1080p 5.1 2.0 x264", "Show S01 COMPLETE 10bit",
                      "Show Season 1 Mp4 x264 AC3 1080p"):
            self.assertEqual(tv(title), "pack", title)

    def test_partial_and_multi_season_refused(self):
        for title in ("Show S01E01-E06", "Show S01E01-E10 1080p", "Show S01E07-08 ITA",
                      "Show S01E01 - S01E08", "Show S01E01E02", "Show S01 Part 1", "Show S01 Vol 1",
                      "Show Season 1 Episode 5", "Show S01 Ep 03", "Show S01 Extras",
                      "Show S01 to S05 Complete", "Show Season 1 and 2", "Show S01 & S02",
                      "Show Season 1 + Season 2", "Show (2018) S01 S05 (1080p)",
                      "Show Seasons 1 to 4", "Show S02 1080p", "Show 1923 S01", "Show 2009 S01",
                      "Show S01E01 24 Hours 1080p",
                      "Show S01 Part1", "Show S01 Pt1", "Show S01 Vol1", "Show S01 Ep03", "Show S01 Episode5",
                      "Show S01 Disc 1", "Show S01 D1", "Show S01 CD1", "Show S01 1of4", "Show S01 First Half",
                      "Show S01 INCOMPLETE", "Show S01 1080p [01-04]", "Show S01 Bonus", "Show S01 Featurettes",
                      "Show S01 Deleted Scenes", "Show Season 1 thru 5", "Show Season 1 through 3",
                      "Show Season 1 (2004) 1080p", "Show S01 2004 1080p BluRay"):
            self.assertIsNone(tv(title), title)

    def test_single_episode(self):
        self.assertEqual(tv("Show 2018 S01E03 720p"), 3)

    def test_movie(self):
        self.assertEqual(movie("Title 2019 REMASTERED 1080p BluRay"), "movie")
        for title in ("Title 1080p", "Title 2 2019", "Title 1977 1080p", "Title 2019 S01E01",
                      "Title 2018 S01 COMPLETE", "Title 2018 2021 Duology",
                      "Title 2019 Complete Series", "Title 2019 Complete Mini-Series", "Title 2019 Season One",
                      "Title 2019 Ep 01"):
            self.assertIsNone(movie(title), title)


def reason(title, size=2e9, seeders=50, limit=8, **flags):
    args = types.SimpleNamespace(any_quality=False, any_language=False, min_seeders=2, res="1080p")
    vars(args).update(flags)
    hit = {"title": title, "size": size, "seeders": seeders, "downloadUrl": "x"}
    return get.hidden_reason(hit, args, ["Title", "Cam"], limit)


class HiddenIsReported(unittest.TestCase):
    def test_reasons(self):
        for title, why in (("Title 2019 1080p HDTS x264", "cinema recording"), ("Title.2019.HDCAM", "cinema recording"),
                           ("Title 2019 2160p WEB-DL", "4K"), ("Title 2019 1080p BluRay REMUX", "remux"),
                           ("Title 2019 VOSTFR 1080p", "no English"), ("Title 2019 OST", "audio or book"),
                           ("Title 2019 1080p BluRay", None), ("Cam 2018 1080p WEB-DL", None),
                           ("Title 2019 4K to 1080p HEVC", None)):
            self.assertEqual(reason(title), why, title)
        self.assertEqual(reason("Title 2019 1080p", size=9e9), "too big")
        self.assertEqual(reason("Title 2019 1080p", size=0), "size unknown")
        self.assertEqual(reason("Title 2019 1080p Trailer"), "trailer")
        self.assertEqual(reason("Title 2019 1080p", size=5e6), "too small to be real")
        self.assertIsNone(reason("Title S01E01 720p", size=9e7, season=1))
        self.assertEqual(reason("Title 2019 1080p", seeders=0), "too few seeders")

    def test_any_quality_keeps_size_limit(self):
        self.assertIsNone(reason("Title 2019 HDTS", any_quality=True))
        self.assertEqual(reason("Title 2019 2160p", size=20e9, any_quality=True), "too big")

    def test_clean_copy_ranks_above_cinema_recording(self):
        args = types.SimpleNamespace(res="1080p")
        clean = {"title": "Title 2019 720p WEB-DL", "size": 1e9, "seeders": 2}
        cam = {"title": "Title 2019 1080p HDTS", "size": 1e9, "seeders": 900}
        self.assertGreater(get.rank(clean, args), get.rank(cam, args))

    def test_numerals(self):
        names = get.with_numerals(["Dune: Part Three"])
        for title in ("Dune Part 3 2026 1080p", "Dune.Part.III.2026.HDTS", "Dune Part Three (2026)"):
            self.assertEqual(get.match_release(title, "movie", names, [2026], None), "movie", title)
        self.assertIsNone(get.match_release("Dune Part Two 2024", "movie", names, [2026], None))


class Searching(unittest.TestCase):
    def run_with(self, reply):
        old, get.api = get.api, lambda base, path, key, timeout=0: reply(path)
        try:
            results, failures = {}, {}
            return get.run_searches(["a", "b", "c"], {1: "One", 2: "Two"}, results, failures), results, failures
        finally:
            get.api = old

    def test_failed_site_is_named_and_others_still_count(self):
        def reply(path):
            if "indexerIds=1&" in path:
                raise TimeoutError
            return [{"title": "Title 2019", "size": 1}]
        full, results, failures = self.run_with(reply)
        self.assertEqual((full, len(results), failures), ({}, 1, {"One": 2}))

    def test_only_overflowing_sites_are_narrowed(self):
        full, _, _ = self.run_with(lambda path: [{"title": "T%d" % n, "size": 1} for n in range(
            get.WINDOW if "indexerIds=2&" in path else 3)])
        self.assertEqual(full, {2: "Two"})

    def test_slow_site_stops_early(self):
        old, clock = get.time, iter(range(0, 9000, 40))
        get.time = types.SimpleNamespace(monotonic=lambda: next(clock))
        asked = []
        try:
            self.run_with(lambda path: asked.append(path) or [{"title": "T", "size": 1}])
        finally:
            get.time = old
        self.assertLess(len(asked), 6)

    def test_plan_uses_plain_words(self):
        broad, _, _ = get.search_plan("movie", ["Dune: Part Three"], [2026, 2025, 2027], None, [])
        self.assertEqual(broad[:2], ["dune part three 2026", "dune part three"])
        self.assertIn("dune part 3 2026", broad)


if __name__ == "__main__":
    unittest.main()
