import os
import sqlite3
from datetime import datetime
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from auth import (
    burn_password_check,
    generate_session_token,
    hash_password,
    hash_token,
    validate_password,
    validate_username,
    verify_password,
)
from database import (
    cleanup_expired_sessions,
    create_session,
    create_user,
    delete_session,
    get_30_day_history,
    get_session_user,
    get_user_by_username,
    init_db,
    save_price_snapshot,
)
from engine import calculate_air_index
from fetcher import BASE_FARES, fetch_live_domestic_fare

app = FastAPI(title="Domestic Air Index API v2")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_private_network=True,
)

# Initialize SQLite database on startup
init_db()


class AuthCredentials(BaseModel):
    username: str
    password: str


def _extract_bearer_token(authorization: Optional[str]) -> str:
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header.",
        )
    return parts[1].strip()


def get_current_user(authorization: Optional[str] = Header(default=None)) -> dict:
    raw_token = _extract_bearer_token(authorization)
    user = get_session_user(hash_token(raw_token))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid. Please sign in again.",
        )
    return user


@app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register(payload: AuthCredentials):
    try:
        username = validate_username(payload.username)
        password = validate_password(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    try:
        user = create_user(username, hash_password(password))
    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username is already taken. Please choose another.",
        )

    cleanup_expired_sessions()
    raw_token, token_hash, expires_at = generate_session_token()
    create_session(user["id"], token_hash, expires_at)

    return {
        "token": raw_token,
        "username": user["username"],
        "expires_at": expires_at,
    }


@app.post("/api/auth/login")
def login(payload: AuthCredentials):
    username = (payload.username or "").strip()
    password = payload.password or ""
    if not username or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username and password are required.",
        )

    user = get_user_by_username(username)
    if not user:
        burn_password_check(password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    if not verify_password(password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    cleanup_expired_sessions()
    raw_token, token_hash, expires_at = generate_session_token()
    create_session(user["id"], token_hash, expires_at)

    return {
        "token": raw_token,
        "username": user["username"],
        "expires_at": expires_at,
    }


@app.get("/api/auth/me")
def me(current_user: dict = Depends(get_current_user)):
    return {
        "id": current_user["id"],
        "username": current_user["username"],
        "created_at": current_user["created_at"],
    }


@app.post("/api/auth/logout")
def logout(authorization: Optional[str] = Header(default=None)):
    if authorization:
        parts = authorization.split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            delete_session(hash_token(parts[1].strip()))
    return {"ok": True}


@app.get("/api/analyze")
def analyze_route(
    route: str = "BOM-DEL",
    days_to_departure: int = 10,
    current_user: dict = Depends(get_current_user),
):
    route = route.upper()

    # 1. Fetch live lowest fare
    live_price, data_source = fetch_live_domestic_fare(route, days_to_departure)

    # 2. Save snapshot to SQLite database
    save_price_snapshot(route, days_to_departure, live_price, data_source)

    # 3. Load historical series & append today's live price
    dates, prices = get_30_day_history(route, BASE_FARES.get(route, 5000))
    today_str = datetime.now().strftime("%Y-%m-%d")
    if not dates or dates[-1] != today_str:
        dates.append(today_str)
        prices.append(live_price)
    else:
        prices[-1] = live_price

    # 4. Run Air Index & 7-Day Trend Forecast
    analysis = calculate_air_index(prices, live_price, days_to_departure)

    return {
        "route": route,
        "days_to_departure": days_to_departure,
        "data_source": data_source,
        "historical_dates": dates,
        "historical_prices": prices,
        **analysis,
    }


# Serve frontend files directly from http://127.0.0.1:8000/ for same-origin access
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend")
if os.path.isdir(FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
