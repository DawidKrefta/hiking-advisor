import requests


def get_weather(latitude: float, longitude: float) -> dict:
    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")
    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")

    response = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,precipitation,wind_speed_10m",
            "timezone": "auto",
        },
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()
    current = payload["current"]
    return {
        "time": current["time"],
        "temperature_c": current["temperature_2m"],
        "precipitation_mm": current["precipitation"],
        "wind_kmh": current["wind_speed_10m"],
    }
