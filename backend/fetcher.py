import os
import requests
from datetime import datetime, timedelta
import random

# Paste your free Amadeus Test API credentials here (or set as environment variables)
AMADEUS_CLIENT_ID = os.getenv("AMADEUS_CLIENT_ID", "YOUR_AMADEUS_API_KEY")
AMADEUS_CLIENT_SECRET = os.getenv("AMADEUS_CLIENT_SECRET", "YOUR_AMADEUS_API_SECRET")

BASE_FARES = {
    "BOM-DEL": 5200,
    "DEL-BLR": 6100,
    "PNQ-BLR": 4300,
    "DEL-GOI": 5800,
    "BOM-BLR": 4100,
}

def get_amadeus_token():
    if AMADEUS_CLIENT_ID == "YOUR_AMADEUS_API_KEY":
        return None
    url = "https://amadeus.com"
    payload = {
        "grant_type": "client_credentials",
        "client_id": AMADEUS_CLIENT_ID,
        "client_secret": AMADEUS_CLIENT_SECRET,
    }
    res = requests.post(url, data=payload, timeout=8)
    if res.status_code == 200:
        return res.json().get("access_token")
    return None

def fetch_live_domestic_fare(route: str, days_to_departure: int):
    origin, destination = route.split("-")
    departure_date = (datetime.now() + timedelta(days=days_to_departure)).strftime("%Y-%m-%d")
    token = get_amadeus_token()

    # 1. Try Live Amadeus API if key is configured
    if token:
        url = "https://amadeus.com"
        headers = {"Authorization": f"Bearer {token}"}
        params = {
            "originLocationCode": origin,
            "destinationLocationCode": destination,
            "departureDate": departure_date,
            "adults": 1,
            "currencyCode": "INR",
            "max": 5,
        }
        try:
            res = requests.get(url, headers=headers, params=params, timeout=10)
            if res.status_code == 200:
                offers = res.json().get("data", [])
                if offers:
                    lowest_fare = min(float(o["price"]["total"]) for o in offers)
                    airline = offers[0]["validatingAirlineCodes"][0]
                    return round(lowest_fare), f"LIVE ({airline})"
        except Exception:
            pass

    # 2. Smart Market Simulation Fallback (until API key is pasted)
    base = BASE_FARES.get(route, 5000)
    urgency = 1.25 if days_to_departure <= 5 else (1.05 if days_to_departure <= 14 else 0.92)
    simulated_live = round(base * urgency * random.uniform(0.94, 1.06))
    return simulated_live, "SIMULATED"
