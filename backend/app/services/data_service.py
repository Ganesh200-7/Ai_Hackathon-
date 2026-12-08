"""Data ingestion, cleaning, Hampel outlier detection, gap handling, and quality reporting."""
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.config import PROCESSED_DIR, PROJECT_ROOT, RAW_DIR, RAW_UPLOADS_DIR, REPORTS_DIR, SAMPLE_DIR
from app.database.db import log_dataset_upload, upsert_source_status
from app.services.weather_service import load_weather_dataframe

CANONICAL_COLUMNS = [
    "state",
    "district",
    "market",
    "commodity",
    "variety",
    "grade",
    "arrival_date",
    "min_price",
    "max_price",
    "modal_price",
    "arrival_quantity",
    "source_type",
    "source_name",
]

COLUMN_ALIASES: Dict[str, List[str]] = {
    "state": ["state", "state_name", "statename", "state name"],
    "district": ["district", "district_name", "districtname", "district name"],
    "market": ["market", "market_name", "marketname", "mandi", "apmc", "market name"],
    "commodity": ["commodity", "commodity_name", "crop", "commodity name"],
    "variety": ["variety", "variety_name", "variety name"],
    "grade": ["grade", "grade_name", "quality"],
    "arrival_date": [
        "arrival_date",
        "date",
        "reported_date",
        "price_date",
        "arrival date",
        "reported date",
    ],
    "min_price": ["min_price", "min price", "min_x0020_price", "min price (rs./quintal)", "minimum_price"],
    "max_price": ["max_price", "max price", "max_x0020_price", "max price (rs./quintal)", "maximum_price"],
    "modal_price": ["modal_price", "modal price", "modal_x0020_price", "modal price (rs./quintal)", "price"],
    "arrival_quantity": [
        "arrival_quantity",
        "arrival_tonnes",
        "arrivals",
        "quantity",
        "arrival_qty",
        "arrivals (tonnes)",
        "arrival quantity (quintals)",
        "arrivals (quintals)",
    ],
}

CROP_CANONICAL_MAP = {
    "tomato": "Tomato",
    "tomatoes": "Tomato",
    "local tomato": "Tomato",
    "hybrid tomato": "Tomato",
    "onion": "Onion",
    "onions": "Onion",
    "red onion": "Onion",
    "bellary onion": "Onion",
    "groundnut": "Groundnut",
    "ground nut": "Groundnut",
    "peanut": "Groundnut",
    "groundnut pods": "Groundnut",
    "dry chilli": "Dry Chilli",
    "dry chillies": "Dry Chilli",
    "red chilli": "Dry Chilli",
    "chilli": "Dry Chilli",
    "chillies": "Dry Chilli",
    "guntur chilli": "Dry Chilli",
    "fresh green chilli": "Fresh Green Chilli",
    "green chilli": "Fresh Green Chilli",
    "fresh chilli": "Fresh Green Chilli",
    "chilli green": "Fresh Green Chilli",
    "paddy": "Paddy",
    "paddy(dhan)": "Paddy",
    "paddy(dhan)(common)": "Paddy",
    "paddy(dhan)(basmati)": "Paddy",
    "paddy(common)": "Paddy",
    "paddy(fine/superfine/grade a)": "Paddy",
    "paddy common": "Paddy",
    "potato": "Potato",
    "potatoes": "Potato",
    "table potato": "Potato",
}


CROP_PRICE_BOUNDS: Dict[str, Tuple[float, float]] = {
    "Tomato": (150.0, 12000.0),
    "Onion": (200.0, 10000.0),
    "Potato": (200.0, 8000.0),
    "Groundnut": (1500.0, 15000.0),
    "Dry Chilli": (3000.0, 35000.0),
    "Fresh Green Chilli": (400.0, 15000.0),
    "Paddy": (900.0, 6000.0),
}


def standardize_crop_name(raw_name: Any) -> str:
    if raw_name is None or (isinstance(raw_name, float) and np.isnan(raw_name)):
        return "Unknown"
    cleaned = " ".join(str(raw_name).strip().split())
    low = cleaned.lower()
    if low in CROP_CANONICAL_MAP:
        return CROP_CANONICAL_MAP[low]
    if "green" in low and "chilli" in low:
        return "Fresh Green Chilli"
    if "dry" in low and "chilli" in low:
        return "Dry Chilli"
    if "paddy" in low:
        return "Paddy"
    return cleaned.title()


def standardize_market_name(raw_name: Any) -> str:
    if raw_name is None or (isinstance(raw_name, float) and np.isnan(raw_name)):
        return "Unknown"
    cleaned = " ".join(str(raw_name).strip().split())
    # Strip APMC/Market yard prefixes & suffixes cleanly while keeping place name
    for prefix in ["APMC ", "A.P.M.C. "]:
        if cleaned.lower().startswith(prefix.lower()):
            cleaned = cleaned[len(prefix) :].strip()
    for suffix in [" APMC", " Market", " Mandi", "(APMC)", " Rythu Bazar"]:
        if cleaned.lower().endswith(suffix.lower()):
            cleaned = cleaned[: -len(suffix)].strip()
    # Collapse patterns like "Pune APMC Pune" -> "Pune" and "Nasik" -> "Nashik"
    if " apmc " in cleaned.lower():
        parts = [p.strip() for p in cleaned.split() if p.strip().lower() != "apmc"]
        if len(parts) >= 2 and parts[0].lower() == parts[-1].lower():
            cleaned = parts[0]
        else:
            cleaned = " ".join(parts)
    if cleaned.lower() == "nasik":
        cleaned = "Nashik"
    if cleaned.lower() == "madanapalli":
        cleaned = "Madanapalle"
    if cleaned.lower().startswith("atmakur ("):
        cleaned = "Atmakur"
    return cleaned.title()


def standardize_columns(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Map differently formatted source headers into canonical columns."""
    out = df.copy()
    norm_to_orig = {str(col).strip().lower().replace("_", " "): col for col in out.columns}
    norm_exact = {str(col).strip().lower(): col for col in out.columns}
    rename_map: Dict[str, str] = {}
    tonnes_converted = False

    for canonical, aliases in COLUMN_ALIASES.items():
        if canonical in out.columns:
            continue
        for alias in aliases:
            if alias in norm_exact:
                rename_map[norm_exact[alias]] = canonical
                if "tonne" in alias.lower():
                    tonnes_converted = True
                break
            alias_space = alias.replace("_", " ")
            if alias_space in norm_to_orig:
                rename_map[norm_to_orig[alias_space]] = canonical
                if "tonne" in alias.lower():
                    tonnes_converted = True
                break

    out = out.rename(columns=rename_map)
    if tonnes_converted and "arrival_quantity" in out.columns:
        out["arrival_quantity"] = pd.to_numeric(out["arrival_quantity"], errors="coerce") * 10.0

    for col in ["variety", "grade"]:
        if col not in out.columns:
            out[col] = "FAQ"
    if "arrival_quantity" not in out.columns:
        out["arrival_quantity"] = np.nan
    if "source_type" not in out.columns:
        out["source_type"] = "DOWNLOADED_SOURCE_DATA"
    if "source_name" not in out.columns:
        out["source_name"] = "Imported Dataset"

    missing_required = [
        c
        for c in ["state", "district", "market", "commodity", "arrival_date", "min_price", "max_price", "modal_price"]
        if c not in out.columns
    ]
    return out, {
        "mapped_columns": rename_map,
        "tonnes_to_quintals_converted": tonnes_converted,
        "missing_required_columns": missing_required,
    }


def _parse_dates_flexible(series: pd.Series) -> pd.Series:
    s = series.astype(str).str.strip()
    iso_mask = s.str.match(r"^\d{4}-\d{2}-\d{2}$")
    out = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    if iso_mask.any():
        out.loc[iso_mask] = pd.to_datetime(s.loc[iso_mask], format="%Y-%m-%d", errors="coerce")
    if (~iso_mask).any():
        out.loc[~iso_mask] = pd.to_datetime(s.loc[~iso_mask], errors="coerce", format="mixed", dayfirst=True)
    return out.dt.strftime("%Y-%m-%d")


def _clean_numeric(series: pd.Series) -> pd.Series:
    s = series.astype(str).str.replace(",", "", regex=False).str.strip()
    s = s.replace({"": np.nan, "nan": np.nan, "None": np.nan, "NA": np.nan, "-": np.nan})
    return pd.to_numeric(s, errors="coerce")


def generate_sample_dataset(output_path: Optional[Path] = None) -> pd.DataFrame:
    """
    Generate a reproducible Andhra Pradesh pilot demonstration dataset.
    Clearly labelled SIMULATED_DEMO_DATA. Includes deliberate Sunday gaps,
    a couple of duplicates, and price spikes so the cleaning pipeline is genuinely exercised.
    """
    target_path = output_path or (SAMPLE_DIR / "sample_mandi_prices.csv")
    rng = np.random.default_rng(42)

    weather_df = load_weather_dataframe()
    end_date = datetime(2026, 12, 5).date()
    if not weather_df.empty and "date" in weather_df.columns:
        try:
            wmax = datetime.strptime(str(weather_df["date"].max()), "%Y-%m-%d").date()
            end_date = wmax
        except Exception:
            pass

    start_date = end_date - timedelta(days=419)
    all_dates = [start_date + timedelta(days=i) for i in range(420)]

    # Lookup real rainfall by (market, date) when available so price/arrival signal aligns realistically
    rain_lookup: Dict[Tuple[str, str], float] = {}
    if not weather_df.empty:
        for _, row in weather_df.iterrows():
            rval = row.get("rainfall_mm")
            if pd.notna(rval):
                rain_lookup[(str(row["market"]), str(row["date"]))] = float(rval)

    crop_configs = {
        "Tomato": {
            "base": 1850.0,
            "amp1": 520.0,
            "amp2": 260.0,
            "vol_base": 480.0,
            "noise": 95.0,
            "variety": "Hybrid",
            "markets": {
                "Kurnool": 0.0,
                "Dhone": -60.0,
                "Yemmiganur": -40.0,
                "Nandyal": 45.0,
                "Adoni": 240.0,
                "Anantapur": 110.0,
                "Madanapalle": 290.0,
            },
        },
        "Onion": {
            "base": 2250.0,
            "amp1": 680.0,
            "amp2": 210.0,
            "vol_base": 920.0,
            "noise": 75.0,
            "variety": "Red Onion",
            "markets": {
                "Kurnool": 0.0,
                "Adoni": 85.0,
                "Nandyal": -35.0,
                "Kadapa": 110.0,
                "Anantapur": 55.0,
                "Yemmiganur": -45.0,
            },
        },
        "Groundnut": {
            "base": 6250.0,
            "amp1": 420.0,
            "amp2": 140.0,
            "vol_base": 640.0,
            "noise": 110.0,
            "variety": "TMV-2",
            "markets": {
                "Kurnool": 0.0,
                "Anantapur": 160.0,
                "Adoni": 90.0,
                "Nandyal": -50.0,
                "Kadapa": 75.0,
            },
        },
        "Dry Chilli": {
            "base": 14800.0,
            "amp1": 1600.0,
            "amp2": 450.0,
            "vol_base": 380.0,
            "noise": 240.0,
            "variety": "Teja",
            "markets": {
                "Guntur": 750.0,
                "Kurnool": 0.0,
                "Nandyal": -220.0,
            },
        },
        "Paddy": {
            "base": 2280.0,
            "amp1": 180.0,
            "amp2": 75.0,
            "vol_base": 1450.0,
            "noise": 38.0,
            "variety": "Sona Masuri",
            "markets": {
                "Kurnool": 0.0,
                "Nandyal": 65.0,
                "Guntur": 95.0,
            },
        },
        "Fresh Green Chilli": {
            "base": 3400.0,
            "amp1": 620.0,
            "amp2": 280.0,
            "vol_base": 210.0,
            "noise": 130.0,
            "variety": "G4 Green",
            "markets": {
                "Kurnool": 0.0,
                "Madanapalle": 210.0,
                "Dhone": -80.0,  # Intentionally made sparse below
            },
        },
    }

    district_by_market = {
        "Kurnool": "Kurnool",
        "Dhone": "Nandyal",
        "Yemmiganur": "Kurnool",
        "Nandyal": "Nandyal",
        "Adoni": "Kurnool",
        "Anantapur": "Anantapur",
        "Kadapa": "YSR Kadapa",
        "Madanapalle": "Annamayya",
        "Guntur": "Guntur",
    }

    rows: List[Dict[str, Any]] = []
    for crop, cfg in crop_configs.items():
        for market, m_offset in cfg["markets"].items():
            # Make Fresh Green Chilli in Dhone sparse (only last 25 days) to demonstrate insufficient-data guard
            active_dates = all_dates[-30:] if (crop == "Fresh Green Chilli" and market == "Dhone") else all_dates
            prev_price = cfg["base"] + m_offset
            prev_arrival = cfg["vol_base"]

            for idx, d in enumerate(active_dates):
                # Realistic market closure on Sundays + occasional public holiday (~4% random weekday closure)
                if d.weekday() == 6 or rng.random() < 0.04:
                    continue

                d_str = d.isoformat()
                day_of_year = d.timetuple().tm_yday
                # Seasonal wave + harvest supply cycle
                seasonal = cfg["amp1"] * np.sin(2 * np.pi * (day_of_year - 60) / 365.0)
                cycle = cfg["amp2"] * np.sin(2 * np.pi * idx / 75.0)
                # Ensure realistic recent dynamics at end of series:
                # Onion rises gently from a local dip; Tomato shows moderate short-term spread between Kurnool and Adoni
                recent_boost = 0.0
                if crop == "Onion" and idx > len(active_dates) - 35:
                    recent_boost = (idx - (len(active_dates) - 35)) * 12.0

                rain_today = rain_lookup.get((market, d_str), float(max(0.0, rng.normal(1.2, 3.0))))
                rain_lag1 = rain_lookup.get((market, (d - timedelta(days=1)).isoformat()), 0.0)

                # Arrivals inversely move with price + suppressed slightly on heavy rain days
                arrival_shock = -0.35 * (seasonal + cycle) / max(cfg["base"], 1.0) * cfg["vol_base"]
                rain_arrival_dip = -min(rain_today, 40.0) * 1.8
                arrival = max(
                    35.0,
                    0.55 * prev_arrival
                    + 0.45 * (cfg["vol_base"] + arrival_shock + rain_arrival_dip)
                    + rng.normal(0, cfg["vol_base"] * 0.12),
                )
                prev_arrival = arrival

                # Price reacts to lagged arrivals & rainfall plus AR(1) continuity
                arrival_pressure = -((arrival - cfg["vol_base"]) / cfg["vol_base"]) * (cfg["base"] * 0.14)
                rain_price_lift = min(rain_lag1, 45.0) * (3.2 if crop in ("Tomato", "Onion", "Fresh Green Chilli") else 0.8)
                target_price = cfg["base"] + m_offset + seasonal + cycle + recent_boost + arrival_pressure + rain_price_lift
                modal = max(350.0, 0.72 * prev_price + 0.28 * target_price + rng.normal(0, cfg["noise"] * 0.45))
                prev_price = modal

                # Deliberate clean-test outlier on 2 mid-series rows
                if crop == "Tomato" and market == "Kurnool" and idx == 180:
                    modal = modal * 2.35
                if crop == "Onion" and market == "Kurnool" and idx == 210:
                    modal = modal * 2.2

                spread = max(60.0, modal * rng.uniform(0.08, 0.14))
                min_p = round(max(200.0, modal - spread * rng.uniform(0.5, 0.9)), 0)
                max_p = round(modal + spread * rng.uniform(0.5, 0.9), 0)

                rec = {
                    "state": "Andhra Pradesh",
                    "district": district_by_market[market],
                    "market": market,
                    "commodity": crop,
                    "variety": cfg["variety"],
                    "grade": "FAQ",
                    "arrival_date": d_str,
                    "min_price": min_p,
                    "max_price": max_p,
                    "modal_price": round(modal, 0),
                    "arrival_quantity": round(arrival, 1),
                    "source_type": "SIMULATED_DEMO_DATA",
                    "source_name": "Mandi Mitra AP Pilot Sample (Simulated)",
                }
                rows.append(rec)

                # Deliberate duplicate row in raw sample to exercise duplicate detection
                if crop == "Tomato" and market == "Kurnool" and idx == 120:
                    rows.append(dict(rec))

    df = pd.DataFrame(rows)
    df.to_csv(target_path, index=False)
    return df


def run_cleaning_pipeline(
    raw_frames: Optional[List[pd.DataFrame]] = None,
    include_sample_fallback: bool = True,
    persist: bool = True,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Execute the full 12-step cleaning pipeline without mutating raw files:
    1. Load sources (API raw, user uploads, downloaded files, sample fallback if needed)
    2. Standardize columns
    3. Parse dates
    4. Standardize crop names (keeping Dry Chilli vs Fresh Green Chilli separate)
    5. Standardize market names
    6. Prices in INR/quintal
    7. Validate numeric values
    8. Detect duplicates
    9. Flag outliers via past-only rolling Hampel/MAD filter (no future leakage!)
    10. Identify missing dates & impute only short gaps (<= 2 days) with is_imputed flag
    11. Persist cleaned dataset
    12. Generate data quality report
    """
    frames: List[pd.DataFrame] = []
    if raw_frames:
        frames.extend(raw_frames)

    # Load any raw API CSVs or uploaded CSV/XLSX
    for folder in [RAW_DIR / "api", RAW_UPLOADS_DIR]:
        if folder.exists():
            for path in sorted(folder.glob("*.csv")):
                try:
                    frames.append(pd.read_csv(path))
                except Exception:
                    pass
            for path in sorted(folder.glob("*.xlsx")):
                try:
                    frames.append(pd.read_excel(path))
                except Exception:
                    pass

    # Also load local user-provided mandi_prices.csv and historical data.gov.in CSVs in project root
    if include_sample_fallback:
        root_prices = PROJECT_ROOT / "mandi_prices.csv"
        if root_prices.exists():
            try:
                mp_df = pd.read_csv(root_prices)
                mp_df["source_type"] = "DOWNLOADED_SOURCE_DATA"
                mp_df["source_name"] = "mandi_prices.csv (User Dataset)"
                frames.append(mp_df)
            except Exception:
                pass

        core_crops = {"Tomato", "Onion", "Potato", "Groundnut", "Dry Chilli", "Fresh Green Chilli", "Paddy"}
        for hist_path in sorted(PROJECT_ROOT.glob("35985678-*.csv")):
            try:
                hdf = pd.read_csv(hist_path)
                hdf_std, _ = standardize_columns(hdf)
                hdf_std["commodity"] = hdf_std["commodity"].apply(standardize_crop_name)
                hdf_std = hdf_std[hdf_std["commodity"].isin(core_crops)].copy()
                hdf_std["arrival_date"] = _parse_dates_flexible(hdf_std["arrival_date"])
                hdf_std = hdf_std[hdf_std["arrival_date"].notna() & (hdf_std["arrival_date"] >= "2022-01-01")].copy()
                if not hdf_std.empty:
                    hdf_std["source_type"] = "DOWNLOADED_SOURCE_DATA"
                    hdf_std["source_name"] = "data.gov.in Historical Dataset (35985678)"
                    frames.append(hdf_std)
            except Exception:
                pass

    # Count non-simulated observations per (state, market, commodity) so 1-day live snapshots enrich history
    # rather than suppressing historical fallback before a market-crop series has >= 60 real obs.
    real_triple_counts: Dict[Tuple[str, str, str], int] = {}
    for f in frames:
        if f.empty:
            continue
        std_check, _ = standardize_columns(f)
        if {"state", "market", "commodity"}.issubset(std_check.columns):
            real_sub = std_check[std_check.get("source_type", "DOWNLOADED_SOURCE_DATA") != "SIMULATED_DEMO_DATA"]
            for st_val, mkt_val, com_val in zip(
                real_sub["state"].astype(str),
                real_sub["market"].apply(standardize_market_name),
                real_sub["commodity"].apply(standardize_crop_name),
            ):
                tkey = (st_val.strip().lower(), mkt_val.strip().lower(), com_val.strip().lower())
                real_triple_counts[tkey] = real_triple_counts.get(tkey, 0) + 1

    covered_triples: set = {tkey for tkey, cnt in real_triple_counts.items() if cnt >= 60}
    # Load clearly-labelled AP pilot fallback ONLY for uncovered (state, market, commodity) triples lacking >=60 real obs
    if include_sample_fallback:
        sample_path = SAMPLE_DIR / "sample_mandi_prices.csv"
        if not sample_path.exists():
            sample_df = generate_sample_dataset(sample_path)
        else:
            sample_df = pd.read_csv(sample_path)
        if not sample_df.empty and covered_triples:
            sample_std, _ = standardize_columns(sample_df)
            keep_mask = [
                (
                    str(st).strip().lower(),
                    standardize_market_name(mkt).strip().lower(),
                    standardize_crop_name(com).strip().lower(),
                )
                not in covered_triples
                for st, mkt, com in zip(sample_std["state"], sample_std["market"], sample_std["commodity"])
            ]
            sample_df = sample_df.loc[keep_mask].copy()
        if not sample_df.empty:
            frames.append(sample_df)

    if not frames:
        empty_df = pd.DataFrame(columns=CANONICAL_COLUMNS + ["is_outlier", "is_imputed", "quality_flag", "clean_modal_price"])
        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "raw_rows": 0,
            "cleaned_rows": 0,
            "data_quality_score": 0.0,
            "message": "No datasets loaded.",
        }
        return empty_df, report

    standardized_parts = []
    for f in frames:
        if f.empty:
            continue
        std_df, _ = standardize_columns(f)
        standardized_parts.append(std_df)

    raw_df = pd.concat(standardized_parts, ignore_index=True)
    raw_count = len(raw_df)

    # Step 3-7: Parse & standardize
    df = raw_df.copy()
    df["state"] = df["state"].fillna("Unknown").astype(str).str.strip().str.title()
    df["district"] = df["district"].fillna("Unknown").astype(str).str.strip().str.title()
    df["market"] = df["market"].apply(standardize_market_name)
    df["commodity"] = df["commodity"].apply(standardize_crop_name)
    df["variety"] = df["variety"].fillna("FAQ").astype(str).str.strip()
    df["grade"] = df["grade"].fillna("FAQ").astype(str).str.strip()
    df["arrival_date"] = _parse_dates_flexible(df["arrival_date"])
    df["min_price"] = _clean_numeric(df["min_price"])
    df["max_price"] = _clean_numeric(df["max_price"])
    df["modal_price"] = _clean_numeric(df["modal_price"])
    df["arrival_quantity"] = _clean_numeric(df["arrival_quantity"])

    invalid_dates = int(df["arrival_date"].isna().sum())
    invalid_prices_mask = df["modal_price"].isna() | (df["modal_price"] <= 0)
    invalid_prices = int(invalid_prices_mask.sum())
    invalid_arrivals_mask = df["arrival_quantity"].notna() & (df["arrival_quantity"] < 0)
    invalid_arrivals = int(invalid_arrivals_mask.sum())
    df.loc[invalid_arrivals_mask, "arrival_quantity"] = np.nan

    # Drop unparseable date or non-positive modal_price from cleaned operational dataset
    valid_df = df[df["arrival_date"].notna() & (~invalid_prices_mask)].copy()

    # Step 8: Detect duplicates (prefer verified data over simulated on exact key collision)
    priority_order = {
        "VERIFIED_SOURCE_DATA": 0,
        "DOWNLOADED_SOURCE_DATA": 1,
        "USER_UPLOADED_DATA": 2,
        "SIMULATED_DEMO_DATA": 3,
    }
    valid_df["_src_priority"] = valid_df["source_type"].map(priority_order).fillna(9)
    valid_df = valid_df.sort_values(["commodity", "market", "arrival_date", "_src_priority"])
    dedup_subset = ["state", "district", "market", "commodity", "variety", "grade", "arrival_date"]
    duplicates_count = int(valid_df.duplicated(subset=dedup_subset, keep="first").sum())
    valid_df = valid_df.drop_duplicates(subset=dedup_subset, keep="first").drop(columns=["_src_priority"])

    # Step 9 & 10: Past-only rolling Hampel/MAD outlier flagging + short-gap identification
    processed_groups: List[pd.DataFrame] = []
    total_missing_days = 0
    total_non_trading_sundays = 0
    total_missing_weekdays = 0
    total_expected_days = 0
    outliers_flagged = 0
    imputed_count = 0
    series_audits: List[Dict[str, Any]] = []

    for (commodity, market), grp in valid_df.groupby(["commodity", "market"], sort=True):
        # Preserve variety/grade metadata; aggregate to daily market-commodity level only when multiple grades exist on same day
        grp = grp.sort_values("arrival_date").copy()
        if grp["arrival_date"].duplicated().any():
            # Record mixed varieties explicitly
            grp = (
                grp.sort_values("arrival_date")
                .groupby("arrival_date", as_index=False)
                .agg(
                    {
                        "state": "first",
                        "district": "first",
                        "market": "first",
                        "commodity": "first",
                        "variety": lambda s: " / ".join(sorted(set(s.astype(str)))),
                        "grade": lambda s: " / ".join(sorted(set(s.astype(str)))),
                        "min_price": "min",
                        "max_price": "max",
                        "modal_price": "median",
                        "arrival_quantity": "sum",
                        "source_type": "first",
                        "source_name": "first",
                    }
                )
            )

        grp["dt"] = pd.to_datetime(grp["arrival_date"])
        min_dt, max_dt = grp["dt"].min(), grp["dt"].max()
        span_days = int((max_dt - min_dt).days) + 1
        actual_obs = len(grp)
        missing_days = max(0, span_days - actual_obs)
        total_missing_days += missing_days
        total_expected_days += span_days

        # Past-only rolling Hampel/MAD outlier check + crop-specific price bounds (strictly shift(1)!)
        prices = grp["modal_price"].astype(float).reset_index(drop=True)
        is_outlier = np.zeros(len(prices), dtype=bool)
        clean_prices = prices.copy()
        quality_flags = ["OK"] * len(prices)
        crop_bounds = CROP_PRICE_BOUNDS.get(str(commodity), (50.0, 60000.0))

        for i in range(len(prices)):
            p_curr = prices.iloc[i]
            p_min = grp["min_price"].iloc[i]
            p_max = grp["max_price"].iloc[i]
            if pd.notna(p_min) and pd.notna(p_max) and (p_curr < p_min or p_curr > p_max):
                quality_flags[i] = "MODAL_OUTSIDE_MIN_MAX"

            if p_curr < crop_bounds[0] or p_curr > crop_bounds[1]:
                is_outlier[i] = True
                quality_flags[i] = "CROP_BOUND_OUTLIER"

            if i >= 7:
                past_win = prices.iloc[max(0, i - 21) : i]
                med = float(past_win.median())
                mad = float((past_win - med).abs().median())
                scale = max(1.4826 * mad, 0.08 * med, 25.0)
                if abs(p_curr - med) > 3.5 * scale:
                    is_outlier[i] = True
                    quality_flags[i] = "HAMPEL_PAST_OUTLIER"
                    # Gentle winsorization only for extreme modeling stability, preserving raw modal_price intact
                    clean_prices.iloc[i] = round(
                        med + np.sign(p_curr - med) * 3.0 * scale, 2
                    )
            if quality_flags[i] == "CROP_BOUND_OUTLIER":
                clean_prices.iloc[i] = float(np.clip(p_curr, crop_bounds[0], crop_bounds[1]))

        outliers_flagged += int(is_outlier.sum())
        grp["is_outlier"] = is_outlier
        grp["clean_modal_price"] = clean_prices.values
        grp["is_imputed"] = False
        grp["quality_flag"] = quality_flags

        # Identify short gaps (1-2 missing calendar days) and mark is_imputed=True
        # Never fabricate long gaps > 2 consecutive days
        full_idx = pd.date_range(min_dt, max_dt, freq="D")
        reindexed = grp.set_index("dt").reindex(full_idx)
        reindexed.index.name = "dt"
        missing_mask = reindexed["modal_price"].isna()
        non_trading_sundays = int((missing_mask & (reindexed.index.dayofweek == 6)).sum())
        missing_weekdays = int((missing_mask & (reindexed.index.dayofweek != 6)).sum())
        total_non_trading_sundays += non_trading_sundays
        total_missing_weekdays += missing_weekdays
        # Identify contiguous gap lengths
        gap_group = (missing_mask != missing_mask.shift()).cumsum()
        gap_lengths = missing_mask.groupby(gap_group).transform("sum")
        short_gap_mask = missing_mask & (gap_lengths <= 2)

        if short_gap_mask.any():
            # Forward-fill strictly from prior observed trading day (never backward fill from future!)
            filled_modal = reindexed["modal_price"].ffill()
            filled_clean = reindexed["clean_modal_price"].ffill()
            filled_min = reindexed["min_price"].ffill()
            filled_max = reindexed["max_price"].ffill()
            for col in ["state", "district", "market", "commodity", "variety", "grade", "source_type", "source_name"]:
                reindexed[col] = reindexed[col].ffill()

            reindexed.loc[short_gap_mask, "modal_price"] = filled_modal.loc[short_gap_mask]
            reindexed.loc[short_gap_mask, "clean_modal_price"] = filled_clean.loc[short_gap_mask]
            reindexed.loc[short_gap_mask, "min_price"] = filled_min.loc[short_gap_mask]
            reindexed.loc[short_gap_mask, "max_price"] = filled_max.loc[short_gap_mask]
            reindexed.loc[short_gap_mask, "is_outlier"] = False
            reindexed.loc[short_gap_mask, "is_imputed"] = True
            reindexed.loc[short_gap_mask, "quality_flag"] = "SHORT_GAP_IMPUTED_FFILL"
            imputed_count += int(short_gap_mask.sum())

        final_grp = reindexed[reindexed["modal_price"].notna()].copy()
        final_grp["is_imputed"] = final_grp["is_imputed"].fillna(False).astype(bool)
        final_grp["is_outlier"] = final_grp["is_outlier"].fillna(False).astype(bool)
        final_grp["arrival_date"] = final_grp.index.strftime("%Y-%m-%d")
        final_grp = final_grp.reset_index(drop=True)
        processed_groups.append(final_grp)

        series_audits.append(
            {
                "commodity": commodity,
                "market": market,
                "state": str(final_grp["state"].iloc[0]),
                "district": str(final_grp["district"].iloc[0]),
                "start_date": str(final_grp["arrival_date"].min()),
                "end_date": str(final_grp["arrival_date"].max()),
                "actual_observations": actual_obs,
                "imputed_short_gap_days": int(final_grp["is_imputed"].sum()),
                "total_rows_after_cleaning": len(final_grp),
                "missing_calendar_days": missing_days,
                "non_trading_sundays": non_trading_sundays,
                "missing_weekday_reports": missing_weekdays,
                "missing_pct": round((missing_days / max(span_days, 1)) * 100.0, 2),
                "outliers_flagged": int(is_outlier.sum()),
                "arrivals_available_pct": round(
                    float(final_grp.loc[~final_grp["is_imputed"], "arrival_quantity"].notna().mean()) * 100.0, 1
                ),
                "forecast_eligible": actual_obs >= 60,
                "source_type": str(final_grp["source_type"].iloc[0]),
            }
        )

    cleaned_df = pd.concat(processed_groups, ignore_index=True)
    if persist:
        cleaned_path = PROCESSED_DIR / "cleaned_mandi_prices.csv"
        cleaned_df.to_csv(cleaned_path, index=False)

    missing_pct_overall = round((total_missing_days / max(total_expected_days, 1)) * 100.0, 2)
    validity_rate = max(0.0, 1.0 - (invalid_dates + invalid_prices) / max(raw_count, 1))
    completeness_rate = max(0.0, 1.0 - missing_pct_overall / 100.0)
    quality_score = round((0.6 * validity_rate + 0.4 * completeness_rate) * 100.0, 1)

    source_breakdown = cleaned_df.groupby("source_type").size().to_dict()
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "raw_rows": raw_count,
        "cleaned_rows": len(cleaned_df),
        "actual_observations": int((~cleaned_df["is_imputed"]).sum()),
        "imputed_short_gap_rows": imputed_count,
        "duplicates_removed": duplicates_count,
        "invalid_dates_dropped": invalid_dates,
        "invalid_prices_dropped": invalid_prices,
        "invalid_arrivals_nulled": invalid_arrivals,
        "outliers_flagged": outliers_flagged,
        "missing_calendar_days_total": total_missing_days,
        "non_trading_sundays_total": total_non_trading_sundays,
        "missing_weekday_reports_total": total_missing_weekdays,
        "missing_record_pct": missing_pct_overall,
        "data_quality_score": quality_score,
        "date_coverage": {
            "start": str(cleaned_df["arrival_date"].min()),
            "end": str(cleaned_df["arrival_date"].max()),
        },
        "source_breakdown": source_breakdown,
        "series_audits": series_audits,
    }

    if persist:
        with open(REPORTS_DIR / "data_quality_report.json", "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

        # Update local dataset status in SQLite
        is_demo_only = list(source_breakdown.keys()) == ["SIMULATED_DEMO_DATA"]
        upsert_source_status(
            source_key="local_dataset",
            source_name="Local Cleaned Market Dataset",
            status="FALLBACK MODE" if is_demo_only else "CONNECTED",
            is_configured=True,
            last_successful_fetch=report["generated_at"],
            latest_observation_date=report["date_coverage"]["end"],
            record_count=report["actual_observations"],
            dataset_category="Historical & Uploaded Mandi Records",
            details={
                "source_breakdown": source_breakdown,
                "data_quality_score": quality_score,
            },
            error_message=(
                "Using SIMULATED_DEMO_DATA fallback because no CEDA/data.gov.in live dataset or user CSV upload is loaded."
                if is_demo_only
                else None
            ),
        )

    return cleaned_df, report


def load_cleaned_market_data() -> pd.DataFrame:
    path = PROCESSED_DIR / "cleaned_mandi_prices.csv"
    if path.exists():
        return pd.read_csv(path)
    df, _ = run_cleaning_pipeline()
    return df


def load_data_quality_report() -> Dict[str, Any]:
    path = REPORTS_DIR / "data_quality_report.json"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    _, report = run_cleaning_pipeline()
    return report


def import_uploaded_dataset(file_bytes: bytes, filename: str) -> Dict[str, Any]:
    """Validate and save user-uploaded CSV or XLSX file, then rerun cleaning pipeline."""
    lower = filename.lower()
    if lower.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(file_bytes))
    elif lower.endswith(".xlsx") or lower.endswith(".xls"):
        df = pd.read_excel(io.BytesIO(file_bytes))
    else:
        raise ValueError("Unsupported file format. Please upload a .csv or .xlsx file.")

    std_df, map_info = standardize_columns(df)
    if map_info["missing_required_columns"]:
        raise ValueError(
            "Missing required columns after mapping: "
            + ", ".join(map_info["missing_required_columns"])
            + ". Expected columns: state, district, market, commodity, arrival_date, min_price, max_price, modal_price."
        )

    std_df["source_type"] = "USER_UPLOADED_DATA"
    std_df["source_name"] = f"User Upload: {filename}"

    safe_name = f"upload_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{Path(filename).stem}.csv"
    save_path = RAW_UPLOADS_DIR / safe_name
    std_df.to_csv(save_path, index=False)

    _, quality_report = run_cleaning_pipeline()
    rows_valid = int(_clean_numeric(std_df["modal_price"]).gt(0).sum())
    rows_flagged = max(0, len(std_df) - rows_valid)
    upload_id = log_dataset_upload(
        filename=filename,
        rows_raw=len(std_df),
        rows_valid=rows_valid,
        rows_flagged=rows_flagged,
        source_classification="USER_UPLOADED_DATA",
        summary={"saved_as": safe_name, "column_mapping": map_info["mapped_columns"]},
    )
    return {
        "upload_id": upload_id,
        "filename": filename,
        "saved_as": safe_name,
        "rows_raw": len(std_df),
        "rows_valid": rows_valid,
        "rows_flagged": rows_flagged,
        "source_classification": "USER_UPLOADED_DATA",
        "column_mapping": map_info["mapped_columns"],
        "data_quality_report": quality_report,
    }
