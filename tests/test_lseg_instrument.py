"""Which LSEG instrument the closes reader asks for, and the currency of what it gets back.

On 2026-12-01 a practice run asked LSEG for a bare ticker. LSEG reads a bare ticker as a RIC of its own, and for that
company the RIC is its listing on another country's exchange: a close in pesos was saved as the price and the report
printed a P/E in the hundred thousands. Every ticker, RIC, date and amount here is made up; a stand-in library
answers, so no session opens and no price is asked for.
"""
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import closes_reader as c  # noqa: E402


class Frame:
    """The little of a pandas DataFrame the reader uses."""

    def __init__(self, columns, rows):
        self.columns, self.rows = columns, rows
        self.empty = not rows

    def iterrows(self):
        return iter(enumerate(dict(zip(self.columns, row)) for row in self.rows))

    def __getitem__(self, column):
        return [row[self.columns.index(column)] for row in self.rows]


CLOSES = ["TR.PriceClose.date", "TR.PriceClose", "TR.PriceClose.Currency"]


def library(lines, conversion=None):
    """A stand-in lseg.data. lines maps an instrument to its close rows, or to an Exception to raise; conversion is
    the list of RICs the symbol conversion returns for any ticker, or an Exception."""
    package, sdk = ModuleType("lseg"), ModuleType("lseg.data")
    package.data = sdk
    session = Mock()
    sdk.session = SimpleNamespace(desktop=SimpleNamespace(Definition=lambda **kwargs: SimpleNamespace(get_session=lambda: session)),
                                  set_default=Mock())
    sdk.HeaderType = SimpleNamespace(NAME="names")

    def get_data(universe, fields, parameters, header_type):
        answer = lines.get(universe[0], Exception(f"Unable to resolve all requested identifiers in {universe}."))
        if isinstance(answer, Exception):
            raise answer
        return Frame(CLOSES, answer)

    def definition(**kwargs):
        if isinstance(conversion, Exception) or conversion is None:
            raise conversion or Exception("no conversion")
        return SimpleNamespace(get_data=lambda: SimpleNamespace(data=SimpleNamespace(df=Frame(["RIC"], [[ric] for ric in conversion]))))

    sdk.get_data = Mock(side_effect=get_data)
    sdk.content = SimpleNamespace(symbol_conversion=SimpleNamespace(
        Definition=definition, SymbolTypes=SimpleNamespace(TICKER_SYMBOL="ticker", RIC="ric"), AssetClass=SimpleNamespace(EQUITIES="equities")))
    return package, sdk


def rows(lines, instrument="ZZZ", conversion=None, include_volume=False):
    package, sdk = library(lines, conversion)
    with patch.dict(sys.modules, {"lseg": package, "lseg.data": sdk}):
        return c._lseg_rows(instrument, "2026-01-01", "2026-01-10", "invented", include_volume=include_volume), sdk


US = [["2026-01-05", 150.5, "USD"]]
ABROAD = [["2026-01-05", 518000, "COP"]]


class TheInstrumentAsked(unittest.TestCase):
    def test_a_bare_ticker_is_converted_to_its_us_ric_before_any_close_is_asked(self):
        # The bare ticker has a line of its own, in another currency. It is never asked for.
        result, sdk = rows({"ZZZ": ABROAD, "ZZZ.O": US}, conversion=["ZZZ.O"])
        self.assertEqual(result["instrument"], "ZZZ.O")
        self.assertEqual([(row["close"], row["currency"]) for row in result["rows"]], [(150.5, "USD")])
        self.assertEqual([call.kwargs["universe"] for call in sdk.get_data.call_args_list], [["ZZZ.O"]])

    def test_a_ric_from_the_map_is_asked_as_it_is(self):
        result, sdk = rows({"ZZZ.N": US}, instrument="ZZZ.N", conversion=["OTHER.O"])
        self.assertEqual(result["instrument"], "ZZZ.N")
        self.assertEqual([call.kwargs["universe"] for call in sdk.get_data.call_args_list], [["ZZZ.N"]])

    def test_with_no_conversion_the_bare_ticker_is_asked_and_dollars_pass(self):
        for conversion in (None, Exception("conversion is down"), ["ZZZ.O", "ZZZ.N"], []):
            with self.subTest(conversion=str(conversion)):
                result, _ = rows({"ZZZ": US}, conversion=conversion)
                self.assertEqual((result["instrument"], result["rows"][0]["close"]), ("ZZZ", 150.5))

    def test_the_currency_is_asked_for_with_and_without_volume(self):
        for include_volume in (False, True):
            _, sdk = rows({"ZZZ": US}, include_volume=include_volume)
            self.assertIn("TR.PriceClose.currency", sdk.get_data.call_args.kwargs["fields"])


class ACloseNotInDollars(unittest.TestCase):
    def test_closes_in_another_currency_are_refused(self):
        # No conversion, so the bare ticker's own line answers, in pesos.
        with self.assertRaises(c.ReaderFailure) as raised:
            rows({"ZZZ": ABROAD})
        self.assertEqual(raised.exception.stage, "currency_check")
        self.assertIn("COP", str(raised.exception.__cause__))

    def test_one_foreign_row_among_dollar_rows_refuses_them_all(self):
        with self.assertRaises(c.ReaderFailure):
            rows({"ZZZ.O": US + [["2026-01-06", 151.0, "CAD"]]}, conversion=["ZZZ.O"])

    def test_a_mapped_instrument_in_another_currency_is_refused_too(self):
        with self.assertRaises(c.ReaderFailure):
            rows({"ZZZ.CN": ABROAD}, instrument="ZZZ.CN")

    def test_a_close_with_no_currency_printed_is_kept(self):
        for blank in (None, "", "nan", "<NA>"):
            with self.subTest(blank=blank):
                result, _ = rows({"ZZZ": [["2026-01-05", 150.5, blank]]})
                self.assertEqual(result["rows"], [{"date": "2026-01-05", "close": 150.5}])

    def test_the_whole_reader_gives_no_price_for_a_foreign_line(self):
        # daily_closes runs the worker in a child process; here the worker's answer is the refusal.
        import json
        import subprocess
        error = json.dumps({"error": {"stage": "currency_check", "type": "ValueError", "message": "LSEG gave closes in COP"}})
        done = subprocess.CompletedProcess([], 0, stdout=error + "\n", stderr="")
        with patch.object(c, "_settings", return_value={"LSEG_APP_KEY": "invented"}), patch.object(c.subprocess, "run", return_value=done), \
                patch.object(c, "_diagnostic") as noted:
            self.assertEqual(c.daily_closes("ZZZ", "2026-01-01", "2026-01-10"), c.NOT_AVAILABLE)
        self.assertEqual(noted.call_args.args[4], "currency_check")


class ARequestThatFailsOnce(unittest.TestCase):
    """On 2026-12-01 about one request in three failed with LSEG's "unexpected error ... during data collection" and
    passed when made again; one such failure left a run without its price."""

    FAILURE = "The unexpected error occurs during data collection. Requested universes: ['ZZZ.O']."

    def ask(self, answers):
        sdk = SimpleNamespace(get_data=Mock(side_effect=answers), HeaderType=SimpleNamespace(NAME="names"))
        with patch.object(c, "_sleep") as waited:
            try:
                got = c._ask(sdk, "ZZZ.O", ["TR.PriceClose"], {})
            except Exception as error:
                got = error
        return got, sdk.get_data.call_count, [call.args[0] for call in waited.call_args_list]

    def test_it_is_made_again_and_the_answer_is_used(self):
        got, calls, waits = self.ask([Exception(self.FAILURE), "the frame"])
        self.assertEqual((got, calls, waits), ("the frame", 2, [3]))

    def test_three_failures_are_a_failure(self):
        got, calls, waits = self.ask([Exception(self.FAILURE)] * 3)
        self.assertIsInstance(got, Exception)
        self.assertEqual((calls, waits), (3, [3, 6]))

    def test_an_instrument_lseg_cannot_resolve_is_asked_once(self):
        got, calls, waits = self.ask([Exception("Unable to resolve all requested identifiers in ['ZZZ'].")])
        self.assertIsInstance(got, Exception)
        self.assertEqual((calls, waits), (1, []))


if __name__ == "__main__":
    unittest.main()
