"""The base rate from WRDS (base_rate.py), on made-up data: no network, no WRDS, no real company.

The rule that matters most is AGENTS.md's rule 2: --check and --releases print no close, no reaction and no median.
"""
import contextlib
import io
import unittest
from datetime import date
from unittest.mock import patch

import base_rate
from base_rate import Stop, closes_from, counts, median_absolute, pick, reaction, values_table, window_days, with_reactions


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


class CrspRows(unittest.TestCase):
    def test_a_negative_price_is_a_bid_ask_middle_and_its_size_is_kept(self):
        self.assertEqual(closes_from([{"permno": 1, "dlycaldt": date(2026, 3, 4), "dlyprc": -50.25}]), {date(2026, 3, 4): 50.25})

    def test_a_missing_or_zero_price_is_left_out(self):
        records = [{"permno": 1, "dlycaldt": "2026-03-04", "dlyprc": None}, {"permno": 1, "dlycaldt": "2026-03-05", "dlyprc": 0},
                   {"permno": 1, "dlycaldt": "2026-03-06", "dlyprc": float("nan")}, {"permno": 1, "dlycaldt": "2026-03-09", "dlyprc": 10}]
        self.assertEqual(closes_from(records), {date(2026, 3, 9): 10.0})

    def test_a_day_with_two_prices_is_left_out(self):
        records = [{"permno": 1, "dlycaldt": "2026-03-04", "dlyprc": 10}, {"permno": 1, "dlycaldt": "2026-03-04", "dlyprc": 11}]
        self.assertEqual(closes_from(records), {})

    def test_two_securities_under_one_ticker_stop_the_run(self):
        records = [{"permno": 1, "dlycaldt": "2026-03-04", "dlyprc": 10}, {"permno": 2, "dlycaldt": "2026-03-04", "dlyprc": 30}]
        with self.assertRaisesRegex(Stop, "2 securities"):
            closes_from(records)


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
                patch("base_rate.wrds_closes", lambda *a, **k: closes), \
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
        self.assertIn("not computed. 7 of 8 releases have both closes", text)
        self.assertIn("not available", text)


class TheLogin(unittest.TestCase):
    def test_no_login_in_env_stops_the_run_and_names_the_setting(self):
        with patch("base_rate.setting", lambda name: ""):
            with self.assertRaisesRegex(Stop, "WRDS_USERNAME and WRDS_PASSWORD"):
                base_rate.wrds_closes("ZZZZ", date(2026, 1, 1), date(2026, 2, 1))

    def test_an_error_never_repeats_the_login(self):
        self.assertEqual(base_rate.scrub("login failed for someone with a-secret-word", ("someone", "a-secret-word")),
                         "login failed for [hidden] with [hidden]")


if __name__ == "__main__":
    unittest.main()
