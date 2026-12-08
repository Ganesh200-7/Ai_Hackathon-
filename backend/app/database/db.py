"""SQLite database initialization and helper queries for application metadata."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import DB_PATH, PROJECT_ROOT, TRANSPORT_RATES_PATH


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_connection(db_path: Path = DB_PATH):
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path = DB_PATH) -> None:
    """Create SQLite tables if missing and seed transport rate cards from sample JSON."""
    with get_connection(db_path) as conn:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS data_source_status (
                source_key TEXT PRIMARY KEY,
                source_name TEXT NOT NULL,
                status TEXT NOT NULL,
                is_configured INTEGER NOT NULL DEFAULT 0,
                last_checked TEXT,
                last_successful_fetch TEXT,
                latest_observation_date TEXT,
                record_count INTEGER NOT NULL DEFAULT 0,
                dataset_category TEXT,
                details_json TEXT,
                error_message TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS dataset_uploads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                uploaded_at TEXT NOT NULL,
                rows_raw INTEGER NOT NULL,
                rows_valid INTEGER NOT NULL,
                rows_flagged INTEGER NOT NULL,
                source_classification TEXT NOT NULL,
                summary_json TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS transport_rates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                origin_mandi TEXT NOT NULL,
                destination_mandi TEXT NOT NULL,
                distance_km REAL NOT NULL,
                distance_is_estimated INTEGER NOT NULL DEFAULT 1,
                vehicle_type TEXT NOT NULL,
                vehicle_capacity_quintals REAL NOT NULL,
                per_km_cost REAL NOT NULL,
                loading_cost_per_quintal REAL NOT NULL,
                unloading_cost_per_quintal REAL NOT NULL,
                handling_cost_per_quintal REAL NOT NULL,
                transit_loss_pct REAL NOT NULL,
                is_simulated INTEGER NOT NULL DEFAULT 1,
                quotation_source TEXT NOT NULL DEFAULT 'SIMULATED_LOCAL_RATE_CARD',
                updated_at TEXT NOT NULL,
                UNIQUE(origin_mandi, destination_mandi)
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS advisory_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                crop TEXT NOT NULL,
                mandi TEXT NOT NULL,
                quantity_quintals REAL NOT NULL,
                recommended_action TEXT NOT NULL,
                confidence TEXT NOT NULL,
                estimated_net_per_quintal REAL,
                payload_json TEXT NOT NULL
            )
            """
        )

        # Seed simulated AP local rate cards only if empty
        existing = cur.execute("SELECT COUNT(*) FROM transport_rates").fetchone()[0]
        if existing == 0 and TRANSPORT_RATES_PATH.exists():
            with open(TRANSPORT_RATES_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            now = _utc_now()
            for card in data.get("rate_cards", []):
                cur.execute(
                    """
                    INSERT OR IGNORE INTO transport_rates (
                        origin_mandi, destination_mandi, distance_km, distance_is_estimated,
                        vehicle_type, vehicle_capacity_quintals, per_km_cost,
                        loading_cost_per_quintal, unloading_cost_per_quintal,
                        handling_cost_per_quintal, transit_loss_pct,
                        is_simulated, quotation_source, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        card["origin_mandi"],
                        card["destination_mandi"],
                        card["distance_km"],
                        1 if card.get("distance_is_estimated", True) else 0,
                        card["vehicle_type"],
                        card["vehicle_capacity_quintals"],
                        card["per_km_cost"],
                        card["loading_cost_per_quintal"],
                        card["unloading_cost_per_quintal"],
                        card["handling_cost_per_quintal"],
                        card["transit_loss_pct"],
                        1 if card.get("is_simulated", True) else 0,
                        card.get("quotation_source", "SIMULATED_LOCAL_RATE_CARD"),
                        now,
                    ),
                )

        # Seed root transport_costs.csv village-to-mandi routes idempotently when present
        root_tc = PROJECT_ROOT / "transport_costs.csv"
        if root_tc.exists():
            try:
                import csv

                with open(root_tc, "r", encoding="utf-8") as cf:
                    reader = csv.DictReader(cf)
                    now_tc = _utc_now()
                    for row in reader:
                        orig = str(row.get("village", "")).strip()
                        dest = str(row.get("mandi", "")).strip()
                        if not orig or not dest:
                            continue
                        dist_km = float(row.get("distance_km") or 20.0)
                        cost_pq = float(row.get("transport_cost_rs_per_quintal") or 50.0)
                        # Calibrate 25q LCV per_km_cost so cost/q matches transport_costs.csv cleanly
                        per_km = round((cost_pq * 25.0) / max(dist_km, 1.0), 2)
                        cur.execute(
                            """
                            INSERT OR IGNORE INTO transport_rates (
                                origin_mandi, destination_mandi, distance_km, distance_is_estimated,
                                vehicle_type, vehicle_capacity_quintals, per_km_cost,
                                loading_cost_per_quintal, unloading_cost_per_quintal,
                                handling_cost_per_quintal, transit_loss_pct,
                                is_simulated, quotation_source, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                orig,
                                dest,
                                dist_km,
                                0,
                                f"Regional Transport (~{row.get('travel_hours', '1.0')}h)",
                                25.0,
                                per_km,
                                0.0,
                                0.0,
                                15.0,
                                round(min(3.5, 0.5 + dist_km * 0.008), 2),
                                0,
                                "DOWNLOADED_SOURCE_DATA (transport_costs.csv)",
                                now_tc,
                            ),
                        )
            except Exception:
                pass


def upsert_source_status(
    source_key: str,
    source_name: str,
    status: str,
    is_configured: bool,
    last_successful_fetch: Optional[str] = None,
    latest_observation_date: Optional[str] = None,
    record_count: int = 0,
    dataset_category: str = "",
    details: Optional[Dict[str, Any]] = None,
    error_message: Optional[str] = None,
    db_path: Path = DB_PATH,
) -> None:
    now = _utc_now()
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT last_successful_fetch, latest_observation_date, record_count FROM data_source_status WHERE source_key = ?",
            (source_key,),
        ).fetchone()
        if not last_successful_fetch and existing:
            last_successful_fetch = existing["last_successful_fetch"]
        if not latest_observation_date and existing:
            latest_observation_date = existing["latest_observation_date"]
        if record_count == 0 and existing and status != "CONNECTED":
            record_count = existing["record_count"]

        conn.execute(
            """
            INSERT INTO data_source_status (
                source_key, source_name, status, is_configured, last_checked,
                last_successful_fetch, latest_observation_date, record_count,
                dataset_category, details_json, error_message
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_key) DO UPDATE SET
                source_name = excluded.source_name,
                status = excluded.status,
                is_configured = excluded.is_configured,
                last_checked = excluded.last_checked,
                last_successful_fetch = COALESCE(excluded.last_successful_fetch, data_source_status.last_successful_fetch),
                latest_observation_date = COALESCE(excluded.latest_observation_date, data_source_status.latest_observation_date),
                record_count = CASE WHEN excluded.record_count > 0 THEN excluded.record_count ELSE data_source_status.record_count END,
                dataset_category = excluded.dataset_category,
                details_json = excluded.details_json,
                error_message = excluded.error_message
            """,
            (
                source_key,
                source_name,
                status,
                1 if is_configured else 0,
                now,
                last_successful_fetch,
                latest_observation_date,
                record_count,
                dataset_category,
                json.dumps(details or {}),
                error_message,
            ),
        )


def get_all_source_statuses(db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM data_source_status ORDER BY source_key").fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["is_configured"] = bool(item["is_configured"])
            item["details"] = json.loads(item.pop("details_json") or "{}")
            result.append(item)
        return result


def list_transport_rates(origin_mandi: Optional[str] = None, db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        if origin_mandi:
            rows = conn.execute(
                "SELECT * FROM transport_rates WHERE LOWER(origin_mandi) = LOWER(?) ORDER BY distance_km ASC",
                (origin_mandi,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM transport_rates ORDER BY origin_mandi, distance_km ASC").fetchall()
        out = []
        for r in rows:
            item = dict(r)
            item["distance_is_estimated"] = bool(item["distance_is_estimated"])
            item["is_simulated"] = bool(item["is_simulated"])
            out.append(item)
        return out


def upsert_transport_rate(card: Dict[str, Any], db_path: Path = DB_PATH) -> Dict[str, Any]:
    now = _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO transport_rates (
                origin_mandi, destination_mandi, distance_km, distance_is_estimated,
                vehicle_type, vehicle_capacity_quintals, per_km_cost,
                loading_cost_per_quintal, unloading_cost_per_quintal,
                handling_cost_per_quintal, transit_loss_pct,
                is_simulated, quotation_source, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(origin_mandi, destination_mandi) DO UPDATE SET
                distance_km = excluded.distance_km,
                distance_is_estimated = excluded.distance_is_estimated,
                vehicle_type = excluded.vehicle_type,
                vehicle_capacity_quintals = excluded.vehicle_capacity_quintals,
                per_km_cost = excluded.per_km_cost,
                loading_cost_per_quintal = excluded.loading_cost_per_quintal,
                unloading_cost_per_quintal = excluded.unloading_cost_per_quintal,
                handling_cost_per_quintal = excluded.handling_cost_per_quintal,
                transit_loss_pct = excluded.transit_loss_pct,
                is_simulated = excluded.is_simulated,
                quotation_source = excluded.quotation_source,
                updated_at = excluded.updated_at
            """,
            (
                card["origin_mandi"],
                card["destination_mandi"],
                float(card["distance_km"]),
                1 if card.get("distance_is_estimated", False) else 0,
                card["vehicle_type"],
                float(card["vehicle_capacity_quintals"]),
                float(card["per_km_cost"]),
                float(card["loading_cost_per_quintal"]),
                float(card["unloading_cost_per_quintal"]),
                float(card["handling_cost_per_quintal"]),
                float(card["transit_loss_pct"]),
                1 if card.get("is_simulated", False) else 0,
                card.get("quotation_source", "USER_TRANSPORTER_QUOTATION"),
                now,
            ),
        )
        row = conn.execute(
            "SELECT * FROM transport_rates WHERE origin_mandi = ? AND destination_mandi = ?",
            (card["origin_mandi"], card["destination_mandi"]),
        ).fetchone()
        res = dict(row)
        res["distance_is_estimated"] = bool(res["distance_is_estimated"])
        res["is_simulated"] = bool(res["is_simulated"])
        return res


def log_dataset_upload(
    filename: str,
    rows_raw: int,
    rows_valid: int,
    rows_flagged: int,
    source_classification: str,
    summary: Dict[str, Any],
    db_path: Path = DB_PATH,
) -> int:
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO dataset_uploads (
                filename, uploaded_at, rows_raw, rows_valid, rows_flagged,
                source_classification, summary_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                filename,
                _utc_now(),
                rows_raw,
                rows_valid,
                rows_flagged,
                source_classification,
                json.dumps(summary),
            ),
        )
        return int(cur.lastrowid)


def list_dataset_uploads(db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM dataset_uploads ORDER BY id DESC LIMIT 25").fetchall()
        out = []
        for r in rows:
            item = dict(r)
            item["summary"] = json.loads(item.pop("summary_json") or "{}")
            out.append(item)
        return out


def log_advisory(
    crop: str,
    mandi: str,
    quantity_quintals: float,
    recommended_action: str,
    confidence: str,
    estimated_net_per_quintal: Optional[float],
    payload: Dict[str, Any],
    db_path: Path = DB_PATH,
) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO advisory_history (
                created_at, crop, mandi, quantity_quintals, recommended_action,
                confidence, estimated_net_per_quintal, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                _utc_now(),
                crop,
                mandi,
                quantity_quintals,
                recommended_action,
                confidence,
                estimated_net_per_quintal,
                json.dumps(payload),
            ),
        )
