import os
import csv
import requests
import pandas as pd
from datetime import date, datetime, timezone

# My camping location
LATITUDE = 37.8651
LONGITUDE = -119.5383
LOCATION_NAME = "Yosemite National Park"

# Camping month and day range
CAMP_MONTH = 8
CAMP_START_DAY = 1
CAMP_END_DAY = 14

def append_daily_log(forecast_rows, path="daily_log.csv"):
    """Keep each run's forecast snapshot; temperatures are Celsius, not observations."""
    fields = ["recorded_at_utc", "forecast_date", "location", "max_temp_c", "min_temp_c"]
    recorded_at = datetime.now(timezone.utc).isoformat()
    needs_header = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="", encoding="utf-8") as log:
        writer = csv.DictWriter(log, fieldnames=fields)
        if needs_header:
            writer.writeheader()
        for row in forecast_rows:
            writer.writerow({
                "recorded_at_utc": recorded_at,
                "forecast_date": row["date"],
                "location": LOCATION_NAME,
                "max_temp_c": row["max_temp"],
                "min_temp_c": row["min_temp"],
            })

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
append_daily_log(forecast_df.to_dict(orient="records"))
print("\nData saved to historical_weather.csv, forecast_weather.csv, and daily_log.csv.")
