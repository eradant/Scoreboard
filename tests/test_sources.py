import json
import os
import sys
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)

import config
import timeutil
from sources import (air, fires, freezing, home, mountains, passes,
                     recent_snow, river, river_forecast, river_week, roads,
                     shasta, snotel)

SETTINGS = {"HOME_LAT": "42.43", "HOME_LON": "-123.32"}
NOW = timeutil.parse_iso("2026-12-23T01:30:00Z")  # Dec 22, 17:30 Pacific
PACIFIC_OFFSET = 8 * 3600
FIXTURES = {
    home: "home", mountains: "mtn", recent_snow: "recent_snow",
    freezing: "freezing", river: "usgs", river_week: "week",
    river_forecast: "fc", snotel: "sno", shasta: "shasta", air: "aqi",
    fires: "fire", passes: "iss", roads: "roads",
}
REFRESH = {
    home: 900, mountains: 3600, recent_snow: 3600, freezing: 3600, river: 900,
    river_week: 21600, river_forecast: 3600, snotel: 21600, shasta: 21600,
    air: 1800, fires: 1800, passes: 21600, roads: 900,
}


def fixture(source):
    path = os.path.join(ROOT, "tests", "fixtures", FIXTURES[source] + ".json")
    with open(path) as f:
        return json.load(f)


def parse(source, doc=None):
    return source.parse(fixture(source) if doc is None else doc, SETTINGS)


def pacific(text):
    return timeutil.parse_iso(text) + PACIFIC_OFFSET


class EverySourceTests(unittest.TestCase):
    def test_name_and_refresh(self):
        for source in FIXTURES:
            self.assertEqual(source.NAME, source.__name__.split(".")[-1])
            self.assertEqual(source.REFRESH_S, REFRESH[source], source.NAME)

    def test_unusable_replies_raise(self):
        bad = (
            {}, [], "<!DOCTYPE html><html><body>Error</body></html>", None,
            {"error": {"code": 400, "message": "Invalid query"}},
            {"error": True, "reason": "Daily API request limit exceeded"},
            {"features": "x", "data": "x", "current": "x", "passes": "x"},
            [None, None, None, None],
        )
        for source in FIXTURES:
            for doc in bad:
                with self.subTest(source=source.NAME, doc=doc):
                    with self.assertRaises(ValueError):
                        source.parse(doc, SETTINGS)


class UrlTests(unittest.TestCase):
    def test_home(self):
        url = home.url(SETTINGS, NOW)
        self.assertIn("latitude=42.43&longitude=-123.32&current=temperature_2m,", url)
        self.assertIn("&forecast_hours=24&", url)
        self.assertIn("&temperature_unit=fahrenheit&wind_speed_unit=mph", url)

    def test_mountain_sources_ask_for_all_four_in_order(self):
        places = ("latitude=42.08,41.32,43.99,43.18"
                  "&longitude=-122.72,-122.20,-121.68,-122.14"
                  "&elevation=2010,2100,2300,1610&")
        for source in (mountains, recent_snow, freezing):
            self.assertIn(places, source.url(SETTINGS, NOW))

    def test_dated_urls_cover_the_last_four_days(self):
        self.assertIn("&beginDate=2026-12-19&endDate=2026-12-22&",
                      snotel.url(SETTINGS, NOW))
        self.assertIn("stationTriplets=341:OR:SNTL,815:OR:SNTL,442:OR:SNTL&",
                      snotel.url(SETTINGS, NOW))
        self.assertTrue(shasta.url(SETTINGS, NOW).endswith(
            "&Start=2026-12-19&End=2026-12-22"))

    def test_river_asks_for_every_gauge(self):
        ids = ",".join("USGS-" + g for g in config.GAUGES)
        self.assertIn("monitoring_location_id=" + ids + "&", river.url(SETTINGS, NOW))

    def test_home_location_goes_into_urls(self):
        self.assertTrue(air.url(SETTINGS, NOW).endswith(
            "latitude=42.43&longitude=-123.32&current=us_aqi"))
        self.assertIn("geometry=-123.32,42.43&", fires.url(SETTINGS, NOW))
        self.assertIn("/25544/42.43/-123.32.json?", passes.url(SETTINGS, NOW))


class FireUrlTests(unittest.TestCase):
    def test_server_leaves_out_contained_and_tiny_fires(self):
        query = urllib.parse.parse_qs(
            urllib.parse.urlsplit(fires.url(SETTINGS, NOW)).query)
        self.assertEqual(query["where"], [
            "IncidentTypeCategory='WF'"
            " AND (PercentContained IS NULL OR PercentContained<100)"
            " AND (IncidentSize IS NULL OR IncidentSize>=1)"])
        self.assertNotIn(" ", fires.url(SETTINGS, NOW))

    def test_asks_for_a_hundred_fires_and_only_what_is_used(self):
        query = urllib.parse.parse_qs(
            urllib.parse.urlsplit(fires.url(SETTINGS, NOW)).query)
        self.assertEqual(query["resultRecordCount"], ["100"])
        self.assertEqual(query["outFields"],
                         ["IncidentName,IncidentSize,PercentContained"])
        self.assertEqual(query["geometryPrecision"], ["3"])


class HomeTests(unittest.TestCase):
    def test_current_and_today(self):
        data = parse(home)
        self.assertEqual(
            [data[k] for k in ("temp", "feels", "code", "wind_mph",
                               "wind_dir", "cloud")],
            [41.0, 36.7, 0, 1.1, 333, 7])
        daily = fixture(home)["daily"]
        self.assertEqual(data["hi"], daily["temperature_2m_max"][0])
        self.assertEqual(data["lo"], daily["temperature_2m_min"][0])

    def test_hours_are_utc_epochs(self):
        hours = parse(home)["hours"]
        self.assertEqual(len(hours), 24)
        self.assertEqual(hours[0][0], pacific("2026-12-22T17:00"))
        hourly = fixture(home)["hourly"]
        self.assertEqual(hours[0][1:], tuple(hourly[k][0] for k in (
            "temperature_2m", "snowfall", "precipitation", "wind_speed_10m",
            "cloud_cover")))

    def test_null_hour_is_skipped(self):
        doc = fixture(home)
        doc["hourly"]["snowfall"][1] = None
        hours = parse(home, doc)["hours"]
        self.assertEqual(len(hours), 23)
        self.assertEqual(hours[1][0], pacific("2026-12-22T19:00"))


class MountainTests(unittest.TestCase):
    def test_url_starts_two_days_ago(self):
        url = mountains.url(SETTINGS, NOW)
        self.assertIn("&past_days=2&", url)
        self.assertIn("&forecast_days=8&", url)

    def test_days_for_each_mountain(self):
        data = parse(mountains)
        self.assertEqual(sorted(data), sorted(config.MOUNTAIN_KEYS))
        for days in data.values():
            self.assertEqual([row[2] for row in days], list(range(20, 30)))
        self.assertEqual(data["ashland"][0], (2026, 12, 20, 11.327, 33.7, 16.8, 75))
        self.assertEqual(data["shasta"][4][:4], (2026, 12, 24, 7.138))

    def test_null_day_is_skipped(self):
        doc = fixture(mountains)
        doc[0]["daily"]["temperature_2m_max"][1] = None
        data = parse(mountains, doc)
        self.assertEqual([row[2] for row in data["ashland"][:2]], [20, 22])
        self.assertEqual(len(data["ashland"]), len(data["shasta"]) - 1)

    def test_short_list_raises_rather_than_shifting_mountains(self):
        for source in (mountains, recent_snow, freezing):
            with self.assertRaises(ValueError):
                parse(source, fixture(source)[1:])


class RecentSnowTests(unittest.TestCase):
    def test_sum_of_last_24_hours(self):
        data = parse(recent_snow)
        for key, reply in zip(config.MOUNTAIN_KEYS, fixture(recent_snow)):
            inches = reply["hourly"]["snowfall"]
            self.assertAlmostEqual(data[key][0], sum(inches[-24:]))
            self.assertAlmostEqual(data[key][1], sum(inches))
        self.assertGreater(data["diamond"][0], 1)
        self.assertGreater(data["diamond"][1], data["diamond"][0])

    def test_no_three_days_from_a_shorter_reply(self):
        doc = fixture(recent_snow)
        for name in ("time", "snowfall"):
            del doc[3]["hourly"][name][0]
        data = parse(recent_snow, doc)["diamond"]
        self.assertAlmostEqual(data[0], 3.692)
        self.assertIsNone(data[1])

    def test_older_hours_are_left_out(self):
        doc = fixture(recent_snow)
        for reply in doc:
            reply["hourly"]["time"].insert(0, "2026-12-19T16:00")
            reply["hourly"]["snowfall"].insert(0, 99.0)
        self.assertEqual(parse(recent_snow, doc), parse(recent_snow))

    def test_nulls_are_skipped(self):
        doc = fixture(recent_snow)
        doc[0]["hourly"]["snowfall"] = [4.0] * 48 + [1.0, None, 2.0] + [None] * 21
        doc[1]["hourly"]["snowfall"] = [None] * 72
        data = parse(recent_snow, doc)
        self.assertEqual(data["ashland"], (3.0, 195.0))
        self.assertNotIn("shasta", data)


class FreezingTests(unittest.TestCase):
    def test_six_hourly_feet(self):
        rows = parse(freezing)["ashland"]
        self.assertEqual(len(rows), 32)
        self.assertEqual(rows[0], (pacific("2026-12-22T00:00"), 2001.312))
        self.assertEqual(rows[1][0] - rows[0][0], 6 * 3600)

    def test_null_is_skipped(self):
        doc = fixture(freezing)
        doc[0]["hourly"]["freezing_level_height"][1] = None
        rows = parse(freezing, doc)["ashland"]
        self.assertEqual(len(rows), 31)
        self.assertEqual(rows[1][0], pacific("2026-12-22T12:00"))


def reading(doc, gauge, code):
    for feature in doc["features"]:
        p = feature["properties"]
        if p["monitoring_location_id"] == "USGS-" + gauge and p["parameter_code"] == code:
            return p
    raise KeyError((gauge, code))


class RiverTests(unittest.TestCase):
    def test_grants_pass_and_all_gauges(self):
        data = parse(river)
        self.assertEqual(sorted(data), sorted(config.GAUGES))
        grants_pass = data["14361500"]
        self.assertEqual(grants_pass["cfs"], 1370)
        self.assertEqual(grants_pass["ft"], 1.29)
        self.assertAlmostEqual(grants_pass["temp_f"], 44.6)  # 7.0 C
        self.assertEqual(grants_pass["at"], NOW)

    def test_null_and_sentinel_values_are_none(self):
        doc = fixture(river)
        reading(doc, "14361500", "00060")["value"] = None
        reading(doc, "14361500", "00010")["value"] = "-999999"
        self.assertEqual(parse(river, doc)["14361500"],
                         {"cfs": None, "ft": 1.29, "temp_f": None, "at": NOW})

    def test_missing_gauge_is_all_none(self):
        doc = fixture(river)
        doc["features"] = [
            f for f in doc["features"]
            if f["properties"]["monitoring_location_id"] != "USGS-14339000"]
        data = parse(river, doc)
        self.assertEqual(data["14339000"],
                         {"cfs": None, "ft": None, "temp_f": None, "at": None})
        self.assertEqual(data["14361500"]["cfs"], 1370)

    def test_at_is_the_oldest_reading_kept_for_that_gauge(self):
        doc = fixture(river)
        reading(doc, "14361500", "00060")["time"] = "2026-12-23T00:00:00+00:00"
        reading(doc, "14361500", "00065")["time"] = "2026-12-23T01:00:00+00:00"
        reading(doc, "14361500", "00010")["time"] = "2026-12-23T00:30:00+00:00"
        data = parse(river, doc)
        self.assertEqual(data["14361500"]["at"],
                         timeutil.parse_iso("2026-12-23T00:00:00Z"))
        self.assertIsInstance(data["14361500"]["at"], int)

    def test_a_field_over_3_hours_behind_its_gauge_is_dropped(self):
        def flow_read_at(time):
            doc = fixture(river)
            reading(doc, "14361500", "00060")["time"] = time
            reading(doc, "14361500", "00065")["time"] = "2026-12-23T01:00Z"
            reading(doc, "14361500", "00010")["time"] = "2026-12-23T01:00Z"
            return parse(river, doc)["14361500"]

        kept = flow_read_at("2026-12-22T22:00Z")
        self.assertEqual(kept["cfs"], 1370)
        self.assertEqual(kept["at"], timeutil.parse_iso("2026-12-22T22:00Z"))
        dropped = flow_read_at("2026-12-22T21:59Z")
        self.assertIsNone(dropped["cfs"])
        self.assertEqual(dropped["ft"], 1.29)
        self.assertEqual(dropped["at"],
                         timeutil.parse_iso("2026-12-23T01:00Z"))

    def test_reading_over_12_hours_behind_the_others_is_dropped(self):
        doc = fixture(river)
        reading(doc, "14361500", "00060")["time"] = "2026-12-22T01:00:00+00:00"
        data = parse(river, doc)
        self.assertIsNone(data["14361500"]["cfs"])
        self.assertEqual(data["14361500"]["ft"], 1.29)


    def test_absurd_flows_and_stages_are_none(self):
        for cfs, ft, kept in ((2000000, 200, True), (2000001, 200.1, False),
                              ("1e300", "1e300", False)):
            doc = fixture(river)
            reading(doc, "14361500", "00060")["value"] = cfs
            reading(doc, "14361500", "00065")["value"] = ft
            gauge = parse(river, doc)["14361500"]
            self.assertEqual((gauge["cfs"], gauge["ft"]),
                             (cfs, ft) if kept else (None, None))
            self.assertIsNotNone(gauge["temp_f"])


class RiverWeekTests(unittest.TestCase):
    def test_a_day_with_an_absurd_flow_is_skipped(self):
        doc = fixture(river_week)
        doc["features"][0]["properties"]["value"] = "1e300"  # Dec 16
        self.assertEqual([d[2] for d in parse(river_week, doc)],
                         [15, 17, 18, 19, 20, 21])

    def test_sorted_by_date(self):
        days = parse(river_week)
        self.assertEqual([d[2] for d in days], [15, 16, 17, 18, 19, 20, 21])
        self.assertEqual(days[0], (2026, 12, 15, 1150))
        self.assertEqual(days[-1], (2026, 12, 21, 1330))

    def test_null_day_is_skipped(self):
        doc = fixture(river_week)
        doc["features"][0]["properties"]["value"] = None  # Dec 16
        self.assertEqual([d[2] for d in parse(river_week, doc)],
                         [15, 17, 18, 19, 20, 21])


class RiverForecastTests(unittest.TestCase):
    def test_peak(self):
        rows = parse(river_forecast)
        self.assertEqual(len(rows), 39)
        peak = max(rows, key=lambda row: row[2])
        self.assertEqual(peak, (timeutil.parse_iso("2026-12-25T18:00Z"), 2.95, 3150))

    def test_a_point_missing_one_value_keeps_the_other(self):
        doc = fixture(river_forecast)
        full = parse(river_forecast)
        doc["data"][0]["primary"] = None
        doc["data"][1]["secondary"] = -999
        rows = parse(river_forecast, doc)
        self.assertEqual(rows[0], (full[0][0], None, full[0][2]))
        self.assertEqual(rows[1], (full[1][0], full[1][1], None))
        self.assertEqual(rows[2:], full[2:])

    def test_a_point_missing_both_values_is_skipped(self):
        doc = fixture(river_forecast)
        doc["data"][0].update(primary=-999, secondary=None)
        self.assertEqual(parse(river_forecast, doc),
                         parse(river_forecast)[1:])

    def test_absurd_values_are_none(self):
        doc = fixture(river_forecast)
        full = parse(river_forecast)
        doc["data"][0]["secondary"] = 2000.1  # thousands of cfs
        doc["data"][1]["primary"] = 1e300
        rows = parse(river_forecast, doc)
        self.assertEqual(rows[0], (full[0][0], full[0][1], None))
        self.assertEqual(rows[1], (full[1][0], None, full[1][2]))

    def test_two_points_at_one_time_still_sort(self):
        doc = fixture(river_forecast)
        doc["data"].append(dict(doc["data"][0], primary=None))
        self.assertEqual(len(parse(river_forecast, doc)), 40)


class SnotelTests(unittest.TestCase):
    def test_latest_values(self):
        data = parse(snotel)
        self.assertEqual(sorted(data), ["ashland", "bachelor", "diamond"])
        self.assertEqual(data["diamond"], {"depth": 12, "swe": 1.5, "median": 4.3,
                                           "change": 8,
                                           "date": (2026, 12, 21),
                                           "swe_date": (2026, 12, 21)})
        self.assertEqual(data["ashland"], {"depth": 12, "swe": 2.8, "median": 6.9,
                                           "change": 3,
                                           "date": (2026, 12, 21),
                                           "swe_date": (2026, 12, 20)})

    def test_null_latest_value_falls_back_a_day(self):
        doc = fixture(snotel)
        depth, water = doc[2]["data"]
        depth["values"][-1]["value"] = None
        water["values"][-1]["value"] = None
        self.assertEqual(parse(snotel, doc)["diamond"],
                         {"depth": 4, "swe": 0.4, "median": 4.1, "change": 4,
                          "date": (2026, 12, 20),
                          "swe_date": (2026, 12, 20)})

    def test_no_change_without_the_day_before(self):
        doc = fixture(snotel)
        doc[2]["data"][0]["values"][-2]["value"] = None
        self.assertIsNone(parse(snotel, doc)["diamond"]["change"])

    def test_water_keeps_its_own_date(self):
        doc = fixture(snotel)
        depth, water = doc[2]["data"]
        water["values"][-1]["value"] = None
        diamond = parse(snotel, doc)["diamond"]
        self.assertEqual(diamond["date"], (2026, 12, 21))
        self.assertEqual(diamond["swe_date"], (2026, 12, 20))
        for row in depth["values"]:
            row["value"] = None
        diamond = parse(snotel, doc)["diamond"]
        self.assertIsNone(diamond["date"])
        self.assertEqual(diamond["swe_date"], (2026, 12, 20))

    def test_missing_station_is_all_none(self):
        data = parse(snotel, fixture(snotel)[1:])
        self.assertEqual(data["ashland"],
                         {"depth": None, "swe": None, "median": None,
                          "change": None,
                          "date": None, "swe_date": None})
        self.assertEqual(data["diamond"]["depth"], 12)


class ShastaTests(unittest.TestCase):
    def test_latest_depth_not_water_content(self):
        self.assertEqual(parse(shasta), {"depth": 27, "date": (2026, 12, 22)})

    def test_missing_markers_are_skipped(self):
        doc = [row for row in fixture(shasta) if row["SENSOR_NUM"] == 18]
        doc[-1]["value"] = -9999
        doc[-2]["value"] = None
        self.assertEqual(parse(shasta, doc), {"depth": 21, "date": (2026, 12, 20)})
        for row in doc:
            row["value"] = -9999
        with self.assertRaises(ValueError):
            parse(shasta, doc)


class AirTests(unittest.TestCase):
    def test_aqi(self):
        aqi = parse(air)["aqi"]
        self.assertIsInstance(aqi, int)
        self.assertEqual(aqi, 42)

    def test_null_raises(self):
        with self.assertRaises(ValueError):
            parse(air, {"current": {"us_aqi": None}})


def fire(name, acres, held, lat, lon):
    return {"attributes": {"IncidentName": name, "IncidentSize": acres,
                           "PercentContained": held},
            "geometry": {"x": lon, "y": lat}}


class FireTests(unittest.TestCase):
    def test_contained_and_tiny_fires_are_dropped(self):
        data = parse(fires)
        self.assertEqual((data["count"], data["capped"]), (1, False))
        self.assertEqual([f["name"] for f in data["nearest"]], ["SHASTA"])
        shasta_fire = data["nearest"][0]
        self.assertEqual(shasta_fire["acres"], 1.62)
        self.assertIsNone(shasta_fire["held"])
        self.assertEqual(shasta_fire["miles"], 65)
        self.assertEqual(shasta_fire["bearing"], "SE")
        self.assertIsInstance(shasta_fire["miles"], int)

    def test_nearest_first_with_compass_bearing(self):
        data = parse(fires, {"features": [
            fire("FAR EAST", 500, 10, 42.43, -122.32),
            fire("NEAR NORTH", None, None, 42.53, -123.32),
            None,
            {"attributes": {"IncidentName": "NO PLACE"}, "geometry": None},
        ]})
        self.assertEqual(
            [(f["name"], f["miles"], f["bearing"], f["acres"], f["held"])
             for f in data["nearest"]],
            [("NEAR NORTH", 7, "N", None, None),
             ("FAR EAST", 51, "E", 500, 10)])

    def test_a_name_that_is_not_text(self):
        for name, said in ((None, "UNNAMED"), ("", "UNNAMED"), (17, "17"),
                           (["A"], "['A']")):
            data = parse(fires, {"features": [
                fire(name, 5, 0, 42.53, -123.32)]})
            self.assertEqual(data["nearest"][0]["name"], said)

    def test_no_fires_is_valid(self):
        self.assertEqual(parse(fires, {"features": []}),
                         {"count": 0, "capped": False, "nearest": []})

    def test_keeps_the_nearest_few_and_counts_them_all(self):
        # Farthest first, and the nearest has no size yet: both ways a
        # reply ordered by size can list them.
        found = [fire("BIG %d" % i, 1000 - i, 0, 42.43 + (40 - i) / 50,
                      -123.32) for i in range(30)]
        found.append(fire("NEW", None, None, 42.44, -123.32))
        data = parse(fires, {"features": found})
        self.assertEqual((data["count"], len(data["nearest"])), (31, 10))
        self.assertEqual(data["nearest"][0]["name"], "NEW")
        self.assertEqual(data["nearest"][1]["name"], "BIG 29")

    def test_says_when_the_server_had_more(self):
        doc = {"features": [fire("ONE", 5, 0, 42.53, -123.32)],
               "exceededTransferLimit": True}
        self.assertTrue(parse(fires, doc)["capped"])


class PassTests(unittest.TestCase):
    def test_passes(self):
        data = parse(passes)
        self.assertEqual(len(data), len(fixture(passes)["passes"]))
        self.assertEqual(
            data[0], (timeutil.parse_iso("2026-12-23T10:52:41Z"), 11, 66))

    def test_null_pass_field_is_skipped(self):
        doc = fixture(passes)
        doc["passes"][0]["max_elevation"] = None
        doc["passes"][1]["end"] = None
        self.assertEqual(len(parse(passes, doc)), len(doc["passes"]) - 2)


class RoadTests(unittest.TestCase):
    def reports(self):
        """The saved reply, with its reports by station."""
        doc = fixture(roads)
        return doc, {r["station-id"]: r for r in doc["road-weather-reports"]}

    def test_both_roads(self):
        data = parse(roads)
        self.assertEqual(sorted(data), ["ashland", "shasta"])
        shasta_road, ashland = data["shasta"], data["ashland"]
        self.assertAlmostEqual(shasta_road.pop("temp_f"), 33.98, 2)
        self.assertEqual(shasta_road, {
            "surface": 1, "chains": "A", "snowing": False,
            "at": timeutil.parse_iso("2026-12-22T23:25:12Z"),
            "until": timeutil.parse_iso("2026-12-23T07:25:00Z")})
        self.assertAlmostEqual(ashland["temp_f"], 24.08, 2)
        self.assertEqual((ashland["surface"], ashland["chains"]), (6, "A"))

    def test_matched_by_station_not_by_order(self):
        doc = fixture(roads)
        doc["road-weather-reports"].reverse()
        self.assertEqual(parse(roads, doc), parse(roads))

    def test_one_road_missing_or_broken_keeps_the_other(self):
        for breakage in (None, "x", {}, {"station-id": 72},
                         {"station-id": 72, "entry-time": "soon"},
                         {"station-id": 72, "entry-time": None}):
            doc, by_station = self.reports()
            doc["road-weather-reports"] = [breakage, by_station[70]]
            with self.subTest(breakage=breakage):
                self.assertEqual(list(parse(roads, doc)), ["shasta"])

    def test_null_and_absent_fields(self):
        for empty in (None, {}, "x"):
            doc, by_station = self.reports()
            report = by_station[72]
            for name in ("expiry-time", "air-temperature", "road-conditions",
                         "weather-conditions", "driving-restriction"):
                report[name] = empty
            got = parse(roads, doc)["ashland"]
            self.assertEqual(
                [got[k] for k in ("temp_f", "surface", "chains", "until",
                                  "snowing")],
                [None, None, None, None, False], empty)
            self.assertIn("shasta", parse(roads, doc))
        doc, by_station = self.reports()
        by_station[72] = {k: by_station[72][k]
                          for k in ("station-id", "entry-time")}
        doc["road-weather-reports"] = [by_station[72]]
        self.assertIsNone(parse(roads, doc)["ashland"]["chains"])

    def test_snowing_only_for_the_snow_weather_codes(self):
        for code, snowing in ((0, False), (6, False), (7.0, True), (8, True),
                              (9, False), (91, False), (None, False)):
            doc, by_station = self.reports()
            by_station[72]["weather-conditions"]["weather-id"] = code
            self.assertIs(parse(roads, doc)["ashland"]["snowing"], snowing,
                          code)

    def test_the_key_is_a_header_and_never_in_the_url(self):
        settings = {"TRIPCHECK_KEY": "not-a-real-key"}
        self.assertEqual(
            roads.url(settings, NOW),
            "https://api.odot.state.or.us/tripcheck/RW/Reports?StationId=70,72")
        self.assertEqual(roads.headers(settings),
                         {"Ocp-Apim-Subscription-Key": "not-a-real-key"})


class BadValueTests(unittest.TestCase):
    def test_nan_and_infinity_are_missing(self):
        for bad in (float("nan"), float("inf"), float("-inf"), "nan", "inf",
                    "NaN", "-Infinity"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    parse(air, {"current": {"us_aqi": bad}})
                doc = fixture(river)
                reading(doc, "14361500", "00060")["value"] = bad
                self.assertIsNone(parse(river, doc)["14361500"]["cfs"])

    def test_non_string_dates_and_times_never_crash(self):
        def set_in(*path):
            def change(doc, value):
                for step in path[:-1]:
                    doc = doc[step]
                doc[path[-1]] = value
            return change

        places = (
            (home, set_in("hourly", "time", 0)),
            (mountains, set_in(0, "daily", "time", 0)),
            (recent_snow, set_in(0, "hourly", "time", 0)),
            (freezing, set_in(0, "hourly", "time", 0)),
            (river, set_in("features", 0, "properties", "time")),
            (river_week, set_in("features", 0, "properties", "time")),
            (river_forecast, set_in("data", 0, "validTime")),
            (snotel, set_in(0, "data", 0, "values", 0, "date")),
            (shasta, set_in(0, "date")),
            (passes, set_in("passes", 0, "start")),
            (passes, set_in("passes", 0, "end")),
        )
        for source, change in places:
            for bad in (20261222, 1.5, True, ["2026-12-22"], {"a": 1}, "  ", None):
                with self.subTest(source=source.NAME, bad=bad):
                    doc = fixture(source)
                    change(doc, bad)
                    try:
                        parse(source, doc)
                    except ValueError:
                        pass


class ConfigTests(unittest.TestCase):
    def test_fetches_only_on_still_screens(self):
        self.assertIs(config.FETCH_ONLY_ON_STILL, True)

    def test_snow_season_screens(self):
        self.assertNotIn("five_day", config.SNOW_SCREENS)
        self.assertEqual(config.SNOW_SCREENS, (
            "snow_report", "diamond_lake", "mountains", "ride_saturday",
            "freezing_level", "snowpack", "road"))

    def test_mountains(self):
        rows = [(m["elevation"], m["base_ft"], m["top_ft"], m.get("drive_h"))
                for m in (config.MOUNTAINS[k] for k in config.MOUNTAIN_KEYS)]
        self.assertEqual(config.MOUNTAIN_KEYS,
                         ("ashland", "shasta", "bachelor", "diamond"))
        self.assertEqual(rows, [(2010, 6344, 7533, 1), (2100, 5500, 7536, 1.75),
                                (2300, 5700, 9065, 3.5), (1610, 5190, 9184, None)])
        self.assertEqual(config.RIDE_KEYS, ("ashland", "shasta", "bachelor"))
        self.assertEqual(config.GAUGES, ("14339000", "14359000", "14361500",
                                         "14372300", "14366000", "14377100"))


if __name__ == "__main__":
    unittest.main()
