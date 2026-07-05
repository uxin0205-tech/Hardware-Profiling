import unittest

from scripts.bandwidth_calculator import format_rows, scenario_metrics


class BandwidthCalculatorTest(unittest.TestCase):
    def test_1080p60_rgb888_bandwidth(self):
        metrics = scenario_metrics(1920, 1080, 60, 3)

        self.assertAlmostEqual(metrics.bytes_per_frame / 1_000_000, 6.2208)
        self.assertAlmostEqual(metrics.mb_per_s, 373.248)
        self.assertAlmostEqual(metrics.mbps, 2985.984)

    def test_result_table_contains_wifi_fit_decision(self):
        rows = format_rows()
        bbox = next(row for row in rows if row["name"] == "bbox-only result @ 60FPS")
        raw = next(row for row in rows if row["name"] == "1080p60 RGB888")

        self.assertEqual(bbox["fits_wifi"], "yes")
        self.assertEqual(raw["fits_wifi"], "no")


if __name__ == "__main__":
    unittest.main()
