import os
import csv
import requests
import pandas as pd
from datetime import date, datetime, timezone
import plotly.graph_objects as go

# My camping location
LATITUDE = 37.8651
LONGITUDE = -119.5383
LOCATION_NAME = "Yosemite National Park"
HOT_THRESHOLD = 80
COLD_THRESHOLD = 45
DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")

# Camping month and day range
CAMP_MONTH = 8
CAMP_START_DAY = 1
CAMP_END_DAY = 14

def append_daily_log(forecast_rows, path="daily_log.csv"):
    """Append current readings and forecast snapshots in one consistent format."""
    fields = [
        "date", "time", "temperature_2m", "temp_f", "recorded_at_utc",
        "location", "max_temp_c", "min_temp_c", "max_temp_f", "min_temp_f",
    ]
    recorded_at = datetime.now(timezone.utc).isoformat()
    needs_header = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="", encoding="utf-8") as log:
        writer = csv.DictWriter(log, fieldnames=fields)
        if needs_header:
            writer.writeheader()
        for row in forecast_rows:
            writer.writerow({**row, "recorded_at_utc": recorded_at})

def get_historical_weather(lat, lon, start_date, end_date):
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date,
        "end_date": end_date,
        "daily": "temperature_2m_max,temperature_2m_min",
        "timezone": "America/Los_Angeles"
    }
    response = requests.get(url, params=params)
    return response.json()
def get_forecast(lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_max,temperature_2m_min",
        "timezone": "America/Los_Angeles",
        "forecast_days": 7
    }
    response = requests.get(url, params=params)
    return response.json()
today = date.today()
current_year = today.year

# Collect historical data for the last 5 years
all_data = []

def get_current_weather(lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m",
        "timezone": "America/Los_Angeles"
    }
    response = requests.get(url, params=params)
    return response.json()

def send_discord_alert(message):
    if not DISCORD_WEBHOOK_URL:
        print("No Discord webhook configured.")
        return

    response = requests.post(
        DISCORD_WEBHOOK_URL,
        json={"content": message}
    )

    if response.status_code == 204:
        print("Discord alert sent.")
    else:
        print(f"Discord alert failed: {response.status_code}")
current_data = get_current_weather(LATITUDE, LONGITUDE)
current_temp = current_data["current"]["temperature_2m"]
current_time = current_data["current"]["time"]
temp_c = current_temp
temp_f = round(temp_c * 9/5 + 32, 1)

if temp_f > HOT_THRESHOLD:
    send_discord_alert(
        f"Heat alert! {temp_f:.1f}F — above your {HOT_THRESHOLD}F threshold."
    )
elif temp_f < COLD_THRESHOLD:
    send_discord_alert(
        f"Cold alert! {temp_f:.1f}F — below your {COLD_THRESHOLD}F threshold."
    )


append_daily_log([{
    "date": str(today),
    "time": current_time,
    "temperature_2m": current_temp,
    "temp_f": temp_f,
    "location": LOCATION_NAME,
}])
print(f"Logged current temperature: {current_temp} degrees C / {temp_f} degrees F at {current_time}")

for year in range(current_year - 5, current_year):
    start = date(year, CAMP_MONTH, CAMP_START_DAY)
    end = date(year, CAMP_MONTH, CAMP_END_DAY)
    data = get_historical_weather(LATITUDE, LONGITUDE, start, end)
    all_data.append(data)
    print(f"Fetched data for {year}")
# Convert to DataFrames and combine
dfs = []
for year_data in all_data:
    df = pd.DataFrame({
        "date": year_data["daily"]["time"],
        "max_temp": year_data["daily"]["temperature_2m_max"],
        "min_temp": year_data["daily"]["temperature_2m_min"]
    })
    dfs.append(df)

historical_df = pd.concat(dfs, ignore_index=True)
# Get the 7-day forecast
forecast_data = get_forecast(LATITUDE, LONGITUDE)
forecast_df = pd.DataFrame({
    "date": forecast_data["daily"]["time"],
    "max_temp": forecast_data["daily"]["temperature_2m_max"],
    "min_temp": forecast_data["daily"]["temperature_2m_min"]
})

# Results
print(f"Weather analysis for {LOCATION_NAME}")
print("=" * 40)

print("\n--- Historical Averages (last 5 years, your camping dates) ---")
print(historical_df)
print(f"\nAverage High: {historical_df['max_temp'].mean():.1f}°C")
print(f"Average Low: {historical_df['min_temp'].mean():.1f}°C")

print("\n--- 7-Day Forecast ---")
print(forecast_df)

# Save to CSV
historical_df.to_csv("historical_weather.csv", index=False)
forecast_df.to_csv("forecast_weather.csv", index=False)
append_daily_log([
    {
        "date": row["date"],
        "location": LOCATION_NAME,
        "max_temp_c": row["max_temp"],
        "min_temp_c": row["min_temp"],
        "max_temp_f": round(row["max_temp"] * 9 / 5 + 32, 1),
        "min_temp_f": round(row["min_temp"] * 9 / 5 + 32, 1),
    }
    for row in forecast_df.to_dict(orient="records")
])
print("\nData saved to historical_weather.csv, forecast_weather.csv, and daily_log.csv.")

def generate_dashboard(df):
    df["datetime"] = pd.to_datetime(df["time"])
    df = df.sort_values("datetime")

    max_idx = df["temp_f"].idxmax()
    min_idx = df["temp_f"].idxmin()

    fig = go.Figure()

    fig.add_scatter(
        x=df["datetime"], y=df["temp_f"],
        mode="lines+markers", name="Temp (F)"
    )
    fig.add_scatter(
        x=[df.loc[max_idx, "datetime"]],
        y=[df.loc[max_idx, "temp_f"]],
        mode="markers+text",
        marker=dict(color="red", size=14, symbol="star"),
        text=[f"Max: {round(df.loc[max_idx, 'temp_f'], 1)}F"],
        textposition="top right", name="Max"
    )
    fig.add_scatter(
        x=[df.loc[min_idx, "datetime"]],
        y=[df.loc[min_idx, "temp_f"]],
        mode="markers+text",
        marker=dict(color="royalblue", size=14, symbol="star"),
        text=[f"Min: {round(df.loc[min_idx, 'temp_f'], 1)}F"],
        textposition="bottom right", name="Min"
    )

    fig.write_html("dashboard.html", include_plotlyjs="cdn")
    print("Dashboard saved to dashboard.html")


dashboard_df = pd.read_csv("daily_log.csv", skipinitialspace=True)
generate_dashboard(dashboard_df)
