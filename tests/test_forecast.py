import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from scripts.forecast_demand import evaluate, read_daily


class ForecastTest(unittest.TestCase):
    def test_forecasts_use_only_past_observations(self):
        start = date(2026, 1, 1)
        original = [(start + timedelta(days=i), i % 7 + i // 7) for i in range(42)]
        changed = original[:-1] + [(original[-1][0], 10000)]
        before = evaluate(original)["predictions"]
        after = evaluate(changed)["predictions"]
        self.assertEqual([r["model"] for r in before], [r["model"] for r in after])
        self.assertNotEqual(before[-1]["actual"], after[-1]["actual"])

    def test_gap_is_unknown(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "daily.csv"
            path.write_text("date,units_sold\n2026-01-01,2\n2026-01-03,0\n")
            with self.assertRaises(ValueError):
                read_daily(path)
