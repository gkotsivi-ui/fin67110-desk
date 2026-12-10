"""The base rate from WRDS (base_rate.py), on made-up data: no network, no WRDS, no real company.

The rule that matters most is AGENTS.md's rule 2: --check and --releases print no close, no reaction and no median.
"""
import contextlib
import io
import unittest
from datetime import date
from unittest.mock import patch

import base_rate
from base_rate import (SOURCES, Stop, agreement, closes_from, compared, counts, median_absolute, pick, reaction,
                       values_table, window_days, with_reactions)


def release(number, day):
    return {"form": "8-K", "accessionNumber": f"0000000001-26-{number:06d}", "filingDate": day,
            "acceptanceDateTime": f"{day}T21:00:00.000Z", "items": "2.02,9.01", "primaryDocument": "a.htm"}


# Ten made-up releases, newest first: number 10 is the newest.
RELEASES = [release(n, f"2026-{n:02d}-10") for n in range(10, 0, -1)]


def rows_with(closes_by_row):
    """Eight rows whose closes are the given (before, after) pairs."""
    rows = [{"accession": f"0000000001-26-{n:06d}", "accepted": "2026-03-04 16:05:00",
             "before": date(2026, 1, n + 1), "after": date(2026, 2, n + 1)} for n in range(len(closes_by_row))]
    closes = {}
    for row, (first, last) in zip(rows, closes_by_row):
        if first is not None:
            closes[row["before"]] = first
        if last is not None:
            closes[row["after"]] = last
    return with_reactions(rows, closes)


class WhichReleases(unittest.TestCase):
    def test_the_eight_before_the_newest_when_no_reference_is_given(self):
        chosen = pick(RELEASES, None)
        self.assertEqual([r["accessionNumber"][-2:] for r in chosen], ["09", "08", "07", "06", "05", "04", "03", "02"])

    def test_the_eight_before_a_named_reference(self):
        chosen = pick(RELEASES, "0000000001-26-000009")
        self.assertEqual([r["accessionNumber"][-2:] for r in chosen], ["08", "07", "06", "05", "04", "03", "02", "01"])

    def test_the_order_of_the_list_does_not_matter(self):
        self.assertEqual(pick(list(reversed(RELEASES)), None), pick(RELEASES, None))

    def test_too_few_earlier_releases_or_an_unknown_reference_gives_none(self):
        self.assertIsNone(pick(RELEASES, "0000000001-26-000008"))  # seven before it
        self.assertIsNone(pick(RELEASES, "0000000009-26-000001"))
        self.assertIsNone(pick([], None))

    def test_an_8k_without_item_202_and_an_amended_8k_are_not_releases(self):
        self.assertTrue(base_rate.is_release(release(1, "2026-01-10"), None))
        self.assertFalse(base_rate.is_release({**release(1, "2026-01-10"), "items": "7.01,9.01"}, None))
        self.assertFalse(base_rate.is_release({**release(1, "2026-01-10"), "form": "8-K/A"}, None))


class TheWindow(unittest.TestCase):
    def test_a_release_after_the_close_runs_from_that_close_to_the_next_days(self):
        self.assertEqual(window_days("2026-03-04 16:05:00"), (date(2026, 3, 4), date(2026, 3, 5)))

    def test_a_release_before_the_open_runs_from_the_day_before_to_that_day(self):
        self.assertEqual(window_days("2026-03-04 07:30:00"), (date(2026, 3, 3), date(2026, 3, 4)))

    def test_a_release_on_friday_evening_ends_on_monday(self):
        self.assertEqual(window_days("2026-03-06 17:00:00"), (date(2026, 3, 6), date(2026, 3, 9)))

    def test_a_release_at_the_close_itself_counts_that_close_as_before(self):
        self.assertEqual(window_days("2026-03-04 16:00:00"), (date(2026, 3, 4), date(2026, 3, 5)))


class TheArithmetic(unittest.TestCase):
    def test_the_reaction_is_the_percent_change_between_the_two_closes(self):
        self.assertAlmostEqual(reaction(100, 104), 4.0)
        self.assertAlmostEqual(reaction(200, 190), -5.0)

    def test_the_median_is_of_the_sizes_not_of_the_signed_reactions(self):
        # Reactions: +1, -2, +3, -4, +5, -6, +7, -8. Their sizes' median is 4.5; the signed median is -0.5.
        rows = rows_with([(100, 101), (100, 98), (100, 103), (100, 96), (100, 105), (100, 94), (100, 107), (100, 92)])
        self.assertAlmostEqual(median_absolute(rows), 4.5)

    def test_no_median_when_a_release_has_no_close(self):
        rows = rows_with([(100, 101)] * 7 + [(100, None)])
        self.assertIsNone(rows[-1]["reaction"])
        self.assertIsNone(median_absolute(rows))

    def test_no_median_of_fewer_than_eight_releases(self):
        self.assertIsNone(median_absolute(rows_with([(100, 101)] * 7)))


class WrdsRows(unittest.TestCase):
    """Each source's query names its columns security, day and close, so one rule reads both."""
    def test_a_negative_price_is_a_bid_ask_middle_and_its_size_is_kept(self):
        self.assertEqual(closes_from([{"security": 1, "day": date(2026, 3, 4), "close": -50.25}]), {date(2026, 3, 4): 50.25})

    def test_a_missing_or_zero_price_is_left_out(self):
        records = [{"security": 1, "day": "2026-03-04", "close": None}, {"security": 1, "day": "2026-03-05", "close": 0},
                   {"security": 1, "day": "2026-03-06", "close": float("nan")}, {"security": 1, "day": "2026-03-09", "close": 10}]
        self.assertEqual(closes_from(records), {date(2026, 3, 9): 10.0})

    def test_a_day_with_two_prices_is_left_out(self):
        records = [{"security": 1, "day": "2026-03-04", "close": 10}, {"security": 1, "day": "2026-03-04", "close": 11}]
        self.assertEqual(closes_from(records), {})

    def test_two_securities_under_one_ticker_stop_the_run(self):
        records = [{"security": "000001-01", "day": "2026-03-04", "close": 10}, {"security": "000001-02", "day": "2026-03-04", "close": 30}]
        with self.assertRaisesRegex(Stop, "2 securities"):
            closes_from(records)

    def test_every_source_asks_for_the_same_three_columns_and_takes_the_same_three_values(self):
        self.assertEqual(sorted(SOURCES), ["compustat", "crsp"])
        for source in SOURCES.values():
            for words in (" as security", " as day", " as close", "%(ticker)s", "%(start)s", "%(end)s"):
                self.assertIn(words, source["sql"])


class TwoSources(unittest.TestCase):
    def test_agreement_counts_the_days_both_have_and_those_equal_to_the_cent(self):
        first = {date(2026, 3, 4): 10.00, date(2026, 3, 5): 20.00, date(2026, 3, 6): 30.00}
        second = {date(2026, 3, 4): 10.004, date(2026, 3, 5): 20.02, date(2026, 3, 9): 30.00}
        self.assertEqual(agreement(first, second), (2, 1))

    def test_compared_passes_only_when_every_shared_day_agrees(self):
        same = {date(2026, 3, 4): 733.77, date(2026, 3, 5): 755.33}
        text, passed = compared(same, {**same, date(2026, 3, 6): 5.0})
        self.assertTrue(passed)
        self.assertIn("days with a close: CRSP 2, Compustat 3, both 2", text)
        self.assertIn("closes equal to the cent on the days both have: 2 of 2", text)
        self.assertNotRegex(text, r"\d\.\d")
        self.assertFalse(compared(same, {date(2026, 3, 4): 733.78, date(2026, 3, 5): 755.33})[1])

    def test_no_shared_day_is_a_fail_not_a_pass(self):
        self.assertFalse(compared({date(2026, 3, 4): 10.0}, {date(2026, 3, 5): 10.0})[1])


class WhatIsPrinted(unittest.TestCase):
    """Made-up closes with digits that appear nowhere else, so a leak is easy to see."""
    PAIRS = [(733.77, 755.33)] * 8

    def run_main(self, *arguments, closes=None, login=("someone", "a-secret-word")):
        windows = [{"accession": f"0000000001-26-{n:06d}", "accepted": "2026-03-04 16:05:00",
                    "before": date(2026, 1, n + 1), "after": date(2026, 2, n + 1)} for n in range(8)]
        if closes is None:
            closes = {**{w["before"]: 733.77 for w in windows}, **{w["after"]: 755.33 for w in windows}}
        settings = {"SEC_USER_AGENT": "Made Up someone@example.edu", "WRDS_USERNAME": login[0], "WRDS_PASSWORD": login[1]}
        out, err = io.StringIO(), io.StringIO()
        with patch("base_rate.setting", lambda name: settings.get(name, "")), \
                patch("base_rate.earlier_releases", lambda *a, **k: []), \
                patch("base_rate.with_windows", lambda desk, releases: windows), \
                patch("base_rate.wrds_closes", lambda *a, **k: closes if not callable(closes) else closes(*a, **k)), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = base_rate.main(["ZZZZ", *arguments])
        return code, out.getvalue(), err.getvalue()

    def test_check_prints_counts_and_pass_and_no_value(self):
        code, out, err = self.run_main("--check")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip().splitlines()[-1], "PASS")
        self.assertIn("closes found in CRSP: 16 of 16", out)
        self.assertIn("reactions computed: 8 of 8", out)
        for leak in ("733", "755", "2.93", "2.9383", "%"):  # the closes, the reaction and the median
            self.assertNotIn(leak, out + err)

    def test_check_fails_when_a_close_is_missing_and_still_prints_no_value(self):
        code, out, err = self.run_main("--check", closes={date(2026, 1, 1): 733.77})
        self.assertEqual(code, 1)
        self.assertEqual(out.strip().splitlines()[-1], "FAIL")
        self.assertIn("closes found in CRSP: 1 of 16", out)
        self.assertIn("median absolute reaction: not computed", out)
        self.assertNotIn("733", out + err)

    def test_the_closes_option_names_compustat_in_the_counts_and_in_the_source_line(self):
        asked = []
        closes = {**{date(2026, 1, n + 1): 733.77 for n in range(8)}, **{date(2026, 2, n + 1): 755.33 for n in range(8)}}

        def reader(ticker, start, end, source="crsp"):
            asked.append(source)
            return closes

        code, out, _ = self.run_main("--check", "--closes", "compustat", closes=reader)
        self.assertEqual((code, asked), (0, ["compustat"]))
        self.assertIn("closes found in Compustat: 16 of 16", out)
        self.assertNotIn("CRSP", out)
        _, out, _ = self.run_main("--closes", "compustat", closes=reader)
        self.assertIn("Source: Compustat daily security file (WRDS), official closes", out)
        _, out, _ = self.run_main(closes=reader)
        self.assertEqual(asked[-1], "crsp")
        self.assertIn("Source: CRSP daily stock file (WRDS), official closes", out)

    def test_compare_asks_both_sources_and_prints_counts_and_no_value(self):
        asked = []

        def reader(ticker, start, end, source="crsp"):
            asked.append(source)
            return {date(2026, 1, 1): 733.77, date(2026, 2, 1): 755.33}

        code, out, err = self.run_main("--compare", closes=reader)
        self.assertEqual((code, sorted(asked)), (0, ["compustat", "crsp"]))
        self.assertIn("closes equal to the cent on the days both have: 2 of 2", out)
        self.assertEqual(out.strip().splitlines()[-1], "PASS")
        for leak in ("733", "755", "%"):
            self.assertNotIn(leak, out + err)

    def test_releases_does_not_ask_wrds(self):
        with patch("base_rate.wrds_closes", side_effect=AssertionError("WRDS was asked")):
            code, out, _ = self.run_main("--releases")
        self.assertEqual(code, 0)
        self.assertIn("WRDS was not asked", out)
        self.assertNotIn("733", out)

    def test_the_members_run_prints_each_row_the_median_and_the_course_footer(self):
        code, out, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("2026-01-01: 733.77", out)
        self.assertIn("Median absolute reaction over 8 releases: 2.9383%", out)
        self.assertTrue(out.rstrip().endswith("Any remaining errors are my own."))

    def test_the_counts_alone_hold_no_value(self):
        text, passed = counts(rows_with(self.PAIRS))
        self.assertTrue(passed)
        self.assertNotRegex(text, r"\d\.\d")

    def test_the_values_table_says_why_there_is_no_median(self):
        text = values_table(rows_with([(100, 101)] * 7 + [(None, 101)]))
        self.assertIn("not computed. 7 of 8 releases have both closes in CRSP", text)
        self.assertIn("7 of 8 releases have both closes in Compustat", values_table(rows_with([(100, 101)] * 7 + [(None, 101)]), source="compustat"))
        self.assertIn("not available", text)


class TheLogin(unittest.TestCase):
    def test_no_login_in_env_stops_the_run_and_names_the_setting(self):
        with patch("base_rate.setting", lambda name: ""):
            with self.assertRaisesRegex(Stop, "WRDS_USERNAME and WRDS_PASSWORD"):
                base_rate.wrds_closes("ZZZZ", date(2026, 1, 1), date(2026, 2, 1))

    def test_a_source_the_command_does_not_know_stops_the_run(self):
        with patch("base_rate.setting", lambda name: "made-up"):
            with self.assertRaisesRegex(Stop, "the closes' source"):
                base_rate.wrds_closes("ZZZZ", date(2026, 1, 1), date(2026, 2, 1), "somewhere")

    def test_an_error_never_repeats_the_login(self):
        self.assertEqual(base_rate.scrub("login failed for someone with a-secret-word", ("someone", "a-secret-word")),
                         "login failed for [hidden] with [hidden]")


if __name__ == "__main__":
    unittest.main()
