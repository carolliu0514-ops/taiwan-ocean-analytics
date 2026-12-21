import unittest
from unittest.mock import Mock

import pandas as pd
import requests

from ocean_data import LOCATIONS, fetch_location, make_insights, summarize


class MarineDataTests(unittest.TestCase):
    def setUp(self):
        self.payload = {"hourly": {
            "time": ["2026-01-01T00:00", "2026-01-01T01:00"],
            "wave_height": [0.5, 1.5],
            "wave_period": [4.0, 8.0],
            "sea_surface_temperature": [24.0, 26.0],
        }}

    def test_fetch_builds_dataframe_and_real_query(self):
        session = Mock()
        response = Mock()
        response.json.return_value = self.payload
        session.get.return_value = response
        frame = fetch_location("基隆近海", session)
        self.assertEqual(len(frame), 2)
        self.assertEqual(frame["地區"].unique().tolist(), ["基隆近海"])
        self.assertEqual(frame["海浪高度（m）"].mean(), 1.0)
        kwargs = session.get.call_args.kwargs
        self.assertEqual(kwargs["params"]["forecast_days"], 7)
        self.assertEqual(kwargs["params"]["hourly"], "wave_height,wave_period,sea_surface_temperature")
        response.raise_for_status.assert_called_once()

    def test_missing_variable_is_missing_not_fabricated(self):
        session = Mock()
        response = Mock()
        payload = {"hourly": {"time": ["2026-01-01T00:00"], "wave_height": [1.0]}}
        response.json.return_value = payload
        session.get.return_value = response
        result = fetch_location("花蓮近海", session)
        self.assertTrue(pd.isna(result.loc[0, "海表溫度（°C）"]))

    def test_rejects_unknown_location_and_bad_shape(self):
        with self.assertRaises(ValueError):
            fetch_location("不存在")
        session = Mock()
        response = Mock()
        response.json.return_value = {"hourly": {}}
        session.get.return_value = response
        with self.assertRaises(ValueError):
            fetch_location("高雄近海", session)

    def test_summary_and_insights_use_real_input_values(self):
        frame = pd.DataFrame({
            "地區": ["基隆近海", "基隆近海", "花蓮近海", "花蓮近海"],
            "海浪高度（m）": [1.0, 3.0, 0.5, 1.5],
            "海浪週期（秒）": [5.0, 7.0, 3.0, 5.0],
            "海表溫度（°C）": [22.0, 24.0, 25.0, 27.0],
        })
        result = summarize(frame)
        keelung = result[result["地區"] == "基隆近海"].iloc[0]
        self.assertEqual(keelung["海浪高度（m）平均"], 2.0)
        self.assertEqual(keelung["海浪高度（m）最大"], 3.0)
        insights = " ".join(make_insights(result))
        self.assertIn("基隆近海", insights)
        self.assertIn("花蓮近海", insights)


if __name__ == "__main__":
    unittest.main()
