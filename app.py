import os
import json
import requests
from collections import defaultdict
from flask import Flask, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "dev-secret")

API_KEY = os.environ.get("OPENWEATHER_API_KEY")  
USE_DUMMY = os.environ.get("USE_DUMMY", "0") == "1"  # set to "1" to use dummy JSON
BASE_DIR = os.path.dirname(__file__)
DUMMY_CURRENT = os.path.join(BASE_DIR, "data", "dummy_current.json")
DUMMY_FORECAST = os.path.join(BASE_DIR, "data", "dummy_forecast.json")


def call_api(url, params):
    # Simple wrapper that raises exceptions on network errors.
    r = requests.get(url, params=params, timeout=6)
    r.raise_for_status()
    return r.json()


def fetch_current(city):
    # Return a small dict with current weather for a city.
    if USE_DUMMY or not API_KEY:
        with open(DUMMY_CURRENT) as f:
            data = json.load(f)
    else:
        params = {"q": city, "units": "metric", "appid": API_KEY}
        data = call_api("https://api.openweathermap.org/data/2.5/weather", params)

    return {
        "city": data.get("name", city),
        "country": data.get("sys", {}).get("country", ""),
        "temp": data["main"]["temp"],
        "humidity": data["main"]["humidity"],
        "description": data["weather"][0]["description"].title(),
        "icon": data["weather"][0]["icon"],
    }


def fetch_forecast(city):
    # Return processed 5-day forecast list and arrays for charting.
    if USE_DUMMY or not API_KEY:
        with open(DUMMY_FORECAST) as f:
            data = json.load(f)
    else:
        params = {"q": city, "units": "metric", "appid": API_KEY}
        data = call_api("https://api.openweathermap.org/data/2.5/forecast", params)

    # Group by date
    daily = defaultdict(lambda: {"min": float("inf"), "max": float("-inf"), "icons": [], "temps": []})
    for item in data.get("list", []):
        date = item["dt_txt"][:10]
        tmin = item["main"].get("temp_min", item["main"].get("temp"))
        tmax = item["main"].get("temp_max", item["main"].get("temp"))
        temp = item["main"].get("temp")
        daily[date]["min"] = min(daily[date]["min"], tmin)
        daily[date]["max"] = max(daily[date]["max"], tmax)
        daily[date]["temps"].append(temp)
        daily[date]["icons"].append({"time": item["dt_txt"][11:], "icon": item["weather"][0]["icon"], "desc": item["weather"][0]["description"]})

    dates = sorted(daily.keys())
    # pick next 5 days 
    forecast_list = []
    for d in dates[:5]:
        icons = daily[d]["icons"]
    
        icon = None
        desc = ""
        for entry in icons:
            if entry["time"].startswith("12:"):
                icon = entry["icon"]; desc = entry["desc"]; break
        if not icon:
            mid = len(icons) // 2
            icon = icons[mid]["icon"]; desc = icons[mid]["desc"]
        forecast_list.append({
            "date": d,
            "min": round(daily[d]["min"], 1),
            "max": round(daily[d]["max"], 1),
            "icon": icon,
            "description": desc.title()
        })

    labels = [f["date"] for f in forecast_list]
    min_temps = [f["min"] for f in forecast_list]
    max_temps = [f["max"] for f in forecast_list]
    avg_temps = [round((a + b) / 2, 1) for a, b in zip(min_temps, max_temps)]

    return forecast_list, labels, min_temps, max_temps, avg_temps


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        city = request.form.get("city", "").strip()
        if not city:
            flash("Please enter a city name.", "warning")
            return redirect(url_for("index"))
        return redirect(url_for("weather", city=city))
    return render_template("index.html")


@app.route("/weather")
def weather():
    city = request.args.get("city", "").strip()
    if not city:
        flash("No city specified.", "warning")
        return redirect(url_for("index"))
    try:
        current = fetch_current(city)
    except Exception as e:
        flash(f"Could not fetch current weather: {e}", "danger")
        return redirect(url_for("index"))
    return render_template("index.html", weather=current)


@app.route("/forecast")
def forecast():
    city = request.args.get("city", "").strip()
    if not city:
        # Show empty forecast page with search box
        return render_template("forecast.html", forecast=None, labels=[], min_temps=[], max_temps=[], avg_temps=[])
    try:
        forecast_list, labels, min_temps, max_temps, avg_temps = fetch_forecast(city)
    except Exception as e:
        flash(f"Could not fetch forecast: {e}", "danger")
        return redirect(url_for("index"))
    return render_template("forecast.html",
                           forecast=forecast_list,
                           labels=labels,
                           min_temps=min_temps,
                           max_temps=max_temps,
                           avg_temps=avg_temps,
                           city=city)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
