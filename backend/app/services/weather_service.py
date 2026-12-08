"""Weather caching, retrieval, and market-date alignment using NASA POWER."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from app.config import MANDI_COORDS_PATH, PROCESSED_DIR, PROJECT_ROOT, RAW_WEATHER_DIR
from app.services.connectors import NASAPowerConnector


def load_mandi_coordinates() -> List[Dict[str, Any]]:
    mandis: List[Dict[str, Any]] = []
    seen = set()
    if MANDI_COORDS_PATH.exists():
        with open(MANDI_COORDS_PATH, "r", encoding="utf-8") as f:
            for item in json.load(f).get("mandis", []):
                mandis.append(item)
                seen.add(str(item["market"]).strip().lower())

    master_csv = PROJECT_ROOT / "mandis_master.csv"
    if master_csv.exists():
        try:
            mdf = pd.read_csv(master_csv)
            for _, row in mdf.iterrows():
                mkt = str(row.get("mandi", "")).strip()
                if mkt and mkt.lower() not in seen:
                    mandis.append(
                        {
                            "market": mkt,
                            "district": str(row.get("district", mkt)).strip(),
                            "state": str(row.get("state", "Maharashtra")).strip(),
                            "latitude": float(row["latitude"]),
                            "longitude": float(row["longitude"]),
                            "market_fee_pct": 1.0,
                            "commission_pct": 2.0,
                            "handling_cost_per_quintal": 25.0,
                            "is_simulated_fee": True,
                        }
                    )
                    seen.add(mkt.lower())
        except Exception:
            pass
    return mandis


def get_mandi_coords(mandi_name: str) -> Optional[Dict[str, Any]]:
    for item in load_mandi_coordinates():
        if item["market"].lower() == mandi_name.strip().lower():
            return item
    return None


def _weather_cache_path(mandi_name: str) -> Path:
    slug = mandi_name.strip().lower().replace(" ", "_")
    return RAW_WEATHER_DIR / f"{slug}.json"


def _load_cached_weather(mandi_name: str) -> List[Dict[str, Any]]:
    path = _weather_cache_path(mandi_name)
    if not path.exists():
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f).get("records", [])
    except Exception:
        return []


def _save_cached_weather(mandi_name: str, location: Dict[str, Any], records: List[Dict[str, Any]]) -> None:
    path = _weather_cache_path(mandi_name)
    dedup = {r["date"]: r for r in records if r.get("date")}
    ordered = [dedup[d] for d in sorted(dedup.keys())]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "mandi": mandi_name,
                "location": location,
                "source_type": "VERIFIED_SOURCE_DATA",
                "source_name": "NASA POWER API (Historical Daily)",
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "records": ordered,
            },
            f,
            indent=2,
        )


def sync_weather_for_mandis(
    mandis: Optional[List[str]] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """
    Download and cache historical NASA POWER daily weather for supported mandis.
    Avoids duplicate downloads when cached dates already cover the requested window.
    """
    coords_list = load_mandi_coordinates()
    if mandis:
        target_set = {m.lower() for m in mandis}
        coords_list = [c for c in coords_list if c["market"].lower() in target_set]

    end_dt = datetime.strptime(end_date, "%Y-%m-%d").date() if end_date else datetime.now(timezone.utc).date()
    start_dt = (
        datetime.strptime(start_date, "%Y-%m-%d").date()
        if start_date
        else end_dt - timedelta(days=440)
    )

    connector = NASAPowerConnector()
    report: Dict[str, Any] = {
        "mandis_synced": [],
        "mandis_cached": [],
        "errors": [],
        "total_records": 0,
        "latest_observation_date": None,
    }
    all_rows: List[Dict[str, Any]] = []

    for mandi_info in coords_list:
        m_name = mandi_info["market"]
        lat = float(mandi_info["latitude"])
        lon = float(mandi_info["longitude"])
        cached = _load_cached_weather(m_name)
        cached_dates = {r["date"] for r in cached}

        fetch_start = start_dt
        need_fetch = force_refresh or not cached
        if cached and not force_refresh:
            min_cached = datetime.strptime(min(cached_dates), "%Y-%m-%d").date()
            max_cached = datetime.strptime(max(cached_dates), "%Y-%m-%d").date()
            # Only fetch missing tail or head if > 3 days behind end_dt
            if min_cached <= start_dt + timedelta(days=3) and (end_dt - max_cached).days <= 3:
                need_fetch = False
            elif min_cached <= start_dt + timedelta(days=3) and max_cached < end_dt:
                fetch_start = max_cached + timedelta(days=1)
                need_fetch = True

        records = list(cached)
        if need_fetch and fetch_start <= end_dt:
            try:
                res = connector.fetch_point_daily(
                    latitude=lat,
                    longitude=lon,
                    start_date=fetch_start.isoformat(),
                    end_date=end_dt.isoformat(),
                )
                records.extend(res["records"])
                _save_cached_weather(m_name, {"latitude": lat, "longitude": lon}, records)
                report["mandis_synced"].append(m_name)
            except Exception as exc:
                report["errors"].append({"mandi": m_name, "error": str(exc)})
                if not cached:
                    continue
        else:
            report["mandis_cached"].append(m_name)

        dedup = {r["date"]: r for r in records}
        for d in sorted(dedup.keys()):
            row = dict(dedup[d])
            row["market"] = m_name
            row["source_type"] = "VERIFIED_SOURCE_DATA"
            row["source_name"] = "NASA POWER API"
            all_rows.append(row)

    # Also merge user-provided weather_rainfall.csv if present in project root
    user_weather_path = PROJECT_ROOT / "weather_rainfall.csv"
    if user_weather_path.exists():
        try:
            uw = pd.read_csv(user_weather_path)
            existing_keys = {(r["market"].lower(), r["date"]) for r in all_rows}
            for _, wr in uw.iterrows():
                dstr = str(wr["date"])[:10]
                mkt = str(wr["district"]).strip()
                if (mkt.lower(), dstr) not in existing_keys:
                    tmax = float(wr["temp_max_c"]) if pd.notna(wr.get("temp_max_c")) else None
                    tmin = float(wr["temp_min_c"]) if pd.notna(wr.get("temp_min_c")) else None
                    tavg = round((tmax + tmin) / 2.0, 2) if (tmax is not None and tmin is not None) else None
                    all_rows.append(
                        {
                            "date": dstr,
                            "rainfall_mm": float(wr["rainfall_mm"]) if pd.notna(wr.get("rainfall_mm")) else None,
                            "temp_avg_c": tavg,
                            "temp_max_c": tmax,
                            "temp_min_c": tmin,
                            "humidity_pct": None,
                            "market": mkt,
                            "source_type": "DOWNLOADED_SOURCE_DATA",
                            "source_name": "weather_rainfall.csv (User Dataset)",
                        }
                    )
        except Exception:
            pass

    if all_rows:
        df = pd.DataFrame(all_rows)
        df = df.sort_values(["market", "date"])
        df.to_csv(PROCESSED_DIR / "weather_daily.csv", index=False)
        report["total_records"] = len(df)
        report["latest_observation_date"] = str(df["date"].max())

    return report


def load_weather_dataframe() -> pd.DataFrame:
    path = PROCESSED_DIR / "weather_daily.csv"
    if path.exists():
        return pd.read_csv(path)
    # Fallback: assemble from individual cached JSON files if present
    rows: List[Dict[str, Any]] = []
    for item in load_mandi_coordinates():
        for rec in _load_cached_weather(item["market"]):
            r = dict(rec)
            r["market"] = item["market"]
            r["source_type"] = "VERIFIED_SOURCE_DATA"
            r["source_name"] = "NASA POWER API"
            rows.append(r)
    if not rows:
        return pd.DataFrame(
            columns=[
                "date",
                "market",
                "rainfall_mm",
                "temp_avg_c",
                "temp_max_c",
                "temp_min_c",
                "humidity_pct",
                "source_type",
                "source_name",
            ]
        )
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False)
    return df


def get_weather_summary(market: str, days: int = 30) -> Dict[str, Any]:
    df = load_weather_dataframe()
    if df.empty:
        return {
            "available": False,
            "market": market,
            "message": "Historical weather observations unavailable. Run update pipeline to fetch NASA POWER observations.",
            "history": [],
        }

    sub = df[df["market"].str.lower() == market.strip().lower()].sort_values("date")
    if sub.empty:
        return {
            "available": False,
            "market": market,
            "message": f"No coordinates or cached NASA POWER weather observations for {market}.",
            "history": [],
        }

    recent = sub.tail(days)
    latest_date = str(recent["date"].max())
    rainfall_7d = float(sub.tail(7)["rainfall_mm"].fillna(0.0).sum())
    rainfall_30d = float(recent["rainfall_mm"].fillna(0.0).sum())
    avg_temp = float(recent["temp_avg_c"].dropna().mean()) if recent["temp_avg_c"].notna().any() else None
    avg_humidity = float(recent["humidity_pct"].dropna().mean()) if recent["humidity_pct"].notna().any() else None

    return {
        "available": True,
        "market": market,
        "source_name": "NASA POWER Agroclimatology Daily API",
        "source_type": "VERIFIED_SOURCE_DATA",
        "is_historical_observation": True,
        "disclaimer": "Historical weather observations only — never presented as future weather forecasts.",
        "latest_observation_date": latest_date,
        "rainfall_7d_mm": round(rainfall_7d, 2),
        "rainfall_30d_mm": round(rainfall_30d, 2),
        "avg_temp_30d_c": round(avg_temp, 2) if avg_temp is not None else None,
        "avg_humidity_30d_pct": round(avg_humidity, 2) if avg_humidity is not None else None,
        "missing_values_count": int(recent["rainfall_mm"].isna().sum()),
        "history": recent.replace({float("nan"): None}).to_dict(orient="records"),
    }
