import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import random

# Base fares (in INR) for popular Indian domestic routes
BASE_FARES = {
    "BOM-DEL": 5200,
    "DEL-BLR": 6100,
    "PNQ-BLR": 4300,
    "DEL-GOI": 5800,
    "BOM-BLR": 4100,
}

def get_historical_and_live_data(route: str, days_to_departure: int):
    """
    Simulates 30 days of historical price tracking + current live fare.
    (Replace this function with live API + SQLite query in Phase 2)
    """
    base = BASE_FARES.get(route, 5000)
    random.seed(hash(route + str(datetime.now().date())))
    
    dates = [(datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(29, -1, -1)]
    prices = []
    
    for i in range(30):
        # Simulate weekend spikes and gradual price climb
        day_factor = 1.12 if (i % 7 in(5,6)) else 0.96
        noise = random.uniform(-0.08, 0.08)
        prices.append(round(base * day_factor * (1 + noise)))
        
    # Simulate real-time price fluctuation based on urgency
    urgency_multiplier = 1.25 if days_to_departure <= 5 else (1.05 if days_to_departure <= 14 else 0.92)
    live_price = round(prices[-1] * urgency_multiplier * random.uniform(0.95, 1.05))
    prices[-1] = live_price
    
    return dates, prices, live_price

def calculate_air_index(prices: list, live_price: int, days_to_departure: int):
    mean_price = np.mean(prices)
    std_price = np.std(prices) if np.std(prices) > 0 else 1
    
    # Z-score normalized to 0-100 scale (50 = normal)
    raw_index = 50 + ((live_price - mean_price) / std_price) * 15
    air_index = int(np.clip(round(raw_index), 0, 100))
    
    # Forecast next 7 days using linear slope + urgency curve
    x = np.arange(len(prices[-10:]))
    y = np.array(prices[-10:])
    slope, _ = np.polyfit(x, y, 1)
    
    future_dates = [(datetime.now() + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(1, 8)]
    forecast_prices = []
    for i in range(1, 8):
        projected = live_price + (slope * i)
        if days_to_departure - i <= 5:
            projected *= 1.04  # Last-minute domestic surge
        forecast_prices.append(round(max(projected, mean_price * 0.75)))
        
    # Determine Trend & Advice
    predicted_avg = np.mean(forecast_prices)
    if predicted_avg > live_price * 1.03:
        trend = "RISING 📈"
    elif predicted_avg < live_price * 0.97:
        trend = "DROPPING 📉"
    else:
        trend = "STABLE ➡️"
        
    if air_index <= 38 or (days_to_departure <= 7 and trend == "RISING 📈"):
        advice = "BOOK NOW — Great fare before prices climb."
        status_color = "green"
    elif air_index >= 68 and days_to_departure > 14:
        advice = "WAIT — Current surge detected; likely to dip."
        status_color = "red"
    else:
        advice = "MONITOR CLOSELY — Normal market fare."
        status_color = "orange"
        
    return {
        "air_index": air_index,
        "live_price": live_price,
        "avg_30d": round(mean_price),
        "trend": trend,
        "advice": advice,
        "status_color": status_color,
        "future_dates": future_dates,
        "forecast_prices": forecast_prices
    }
