"""Snow depth on Mt Shasta, from the Sand Flat station."""

from sources import (date_parts, last_four_days, newest, num,
                     require)

NAME = "shasta"
REFRESH_S = 6 * 60 * 60

_DEPTH_SENSOR = 18


def url(settings, now):
    return ("https://cdec.water.ca.gov/dynamicapp/req/JSONDataServlet"
            "?Stations=SDF&SensorNums=18,3&dur_code=D"
            "&Start={}&End={}".format(*last_four_days(now)))


def parse(doc, settings):
    if not isinstance(doc, list):
        raise ValueError("expected a list of readings")
    latest = newest(row for row in doc if isinstance(row, dict)
                    and row.get("SENSOR_NUM") == _DEPTH_SENSOR)
    require(latest)
    return {"depth": num(latest["value"]),
            "date": date_parts(latest["date"])}
