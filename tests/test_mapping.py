import json
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest


PAGE = next((Path(__file__).resolve().parents[1] / "pages").glob("*Mapping_Demo.py"))
DATA = {
    "bike_rental_stats.json": {"lon": [-122.4], "lat": [37.7]},
    "bart_stop_stats.json": {"lon": [-122.4], "lat": [37.7], "exits": [18], "name": ["Test"]},
    "bart_path_stats.json": {
        "lon": [-122.4], "lat": [37.7], "lon2": [-122.35], "lat2": [37.71], "outbound": [2]
    },
}


class MapSelectionTest(unittest.TestCase):
    def setUp(self):
        st.cache_data.clear()
        self.reads = []
        self.unavailable = set()
        fake = patch("pandas.read_json", side_effect=self.load_fixture)
        fake.start()
        self.addCleanup(fake.stop)
        self.addCleanup(st.cache_data.clear)
        self.app = AppTest.from_file(str(PAGE)).run()
        self.assertEqual(self.app.exception, [])

    def load_fixture(self, url):
        name = url.rsplit("/", 1)[-1]
        self.reads.append(name)
        if name in self.unavailable:
            raise URLError("fixture offline")
        return pd.DataFrame(DATA[name])

    def layer_types(self):
        chart, = self.app.get("deck_gl_json_chart")
        return [row["@@type"] for row in json.loads(chart.proto.json)["layers"]]

    def rerun_uncached(self, *disabled):
        for box in self.app.checkbox:
            box.set_value(box.label not in disabled)
        st.cache_data.clear()
        self.reads.clear()
        self.app.run()
        self.assertEqual(self.app.exception, [])

    def test_default_map_keeps_all_layers_in_order(self):
        self.assertEqual(self.reads, list(DATA))
        self.assertEqual(self.layer_types(), ["HexagonLayer", "ScatterplotLayer", "TextLayer", "ArcLayer"])

    def test_only_selected_layers_load_and_shared_data_is_read_once(self):
        self.unavailable.update(["bike_rental_stats.json", "bart_path_stats.json"])
        self.rerun_uncached("Bike Rentals", "Outbound Flow")
        self.assertEqual(self.reads, ["bart_stop_stats.json"])
        self.assertEqual(self.layer_types(), ["ScatterplotLayer", "TextLayer"])

    def test_no_layers_means_no_download(self):
        self.rerun_uncached(*(box.label for box in self.app.checkbox))
        self.assertEqual(self.reads, [])
        self.assertEqual(self.app.error[0].value, "Please choose at least one layer above.")

    def test_selected_unavailable_data_keeps_the_connection_error(self):
        self.unavailable.add("bart_stop_stats.json")
        self.rerun_uncached("Bike Rentals", "Outbound Flow")
        self.assertEqual(self.reads, ["bart_stop_stats.json"])
        self.assertIn("fixture offline", self.app.error[0].value)
