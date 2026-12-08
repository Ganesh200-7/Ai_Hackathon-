"""External data connectors for CEDA Agmarknet, data.gov.in, and NASA POWER."""
from datetime import datetime, timedelta, timezone
import json
import time
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import requests

from app.config import RAW_API_DIR, settings
from app.database.db import upsert_source_status


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _request_with_retry(
    method: str,
    url: str,
    *,
    headers: Optional[Dict[str, str]] = None,
    params: Optional[Dict[str, Any]] = None,
    json_body: Optional[Dict[str, Any]] = None,
    timeout: int = 12,
    retries: int = 2,
) -> requests.Response:
    """Perform HTTP request with bounded retries on transient errors or rate limits."""
    last_exc: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            resp = requests.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=json_body,
                timeout=timeout,
            )
            if resp.status_code == 429:
                retry_after = 0.0
                try:
                    retry_after = float(resp.headers.get("Retry-After", "0") or 0)
                except ValueError:
                    retry_after = 0.0
                if attempt < retries and 0 < retry_after <= 5.0:
                    time.sleep(retry_after)
                    continue
                return resp
            if resp.status_code in (500, 502, 503, 504) and attempt < retries:
                time.sleep(0.8 * (attempt + 1))
                continue
            return resp
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(0.8 * (attempt + 1))
                continue
            raise
    if last_exc:
        raise last_exc
    raise RuntimeError("Request failed without response")


class CEDAConnector:
    """
    Connector for Ashoka University CEDA Agri-Market Data API.
    Spec verified from https://api.ceda.ashoka.edu.in/documentation/ (Bearer JWT auth).
    """

    source_key = "ceda"
    source_name = "CEDA Agri-Market Data (Ashoka University / AGMARKNET)"

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        self.api_key = (api_key if api_key is not None else settings.ceda_api_key).strip()
        self.base_url = (base_url or settings.ceda_base_url).rstrip("/")

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def test_connection(self) -> Dict[str, Any]:
        if not self.api_key:
            msg = (
                "CEDA_API_KEY is not configured. Register at https://api.ceda.ashoka.edu.in/ "
                "using email OTP and add CEDA_API_KEY to backend/.env."
            )
            upsert_source_status(
                source_key=self.source_key,
                source_name=self.source_name,
                status="NOT CONFIGURED",
                is_configured=False,
                dataset_category="Historical Mandi Prices & Arrival Quantities",
                details={
                    "docs_url": "https://api.ceda.ashoka.edu.in/documentation/",
                    "registration_url": "https://api.ceda.ashoka.edu.in/",
                    "auth_method": "Bearer JWT Header (Authorization: Bearer <CEDA_API_KEY>)",
                    "endpoints": [
                        "GET /agmarknet/commodities",
                        "GET /agmarknet/geographies",
                        "POST /agmarknet/markets",
                        "POST /agmarknet/prices",
                        "POST /agmarknet/quantities",
                    ],
                },
                error_message=msg,
            )
            return {
                "source_key": self.source_key,
                "source_name": self.source_name,
                "status": "NOT CONFIGURED",
                "is_configured": False,
                "connected": False,
                "available_categories": [],
                "error_message": msg,
            }

        try:
            resp = _request_with_retry(
                "GET",
                f"{self.base_url}/agmarknet/commodities",
                headers=self._headers(),
                timeout=12,
            )
            if resp.status_code == 401:
                msg = "CEDA API rejected the configured CEDA_API_KEY (HTTP 401 Unauthorized)."
                upsert_source_status(
                    self.source_key,
                    self.source_name,
                    "ERROR",
                    True,
                    dataset_category="Historical Mandi Prices & Arrival Quantities",
                    error_message=msg,
                )
                return {
                    "source_key": self.source_key,
                    "source_name": self.source_name,
                    "status": "ERROR",
                    "is_configured": True,
                    "connected": False,
                    "error_message": msg,
                }
            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After") or resp.headers.get("RateLimit-Reset") or "later"
                cached_exists = (RAW_API_DIR / "ceda_ap_pilot.csv").exists()
                msg = (
                    f"CEDA API rate-limited (40 req/hour quota, resets in ~{retry_after}s). "
                    + ("Using cached CEDA snapshot." if cached_exists else "Using local/fallback datasets gracefully.")
                )
                upsert_source_status(
                    self.source_key,
                    self.source_name,
                    "RATE_LIMITED",
                    True,
                    dataset_category="Historical Mandi Prices & Arrival Quantities",
                    details={"retry_after_seconds": retry_after, "cached_snapshot": cached_exists},
                    error_message=msg,
                )
                return {
                    "source_key": self.source_key,
                    "source_name": self.source_name,
                    "status": "RATE_LIMITED",
                    "is_configured": True,
                    "connected": False,
                    "retry_after_seconds": retry_after,
                    "cached_snapshot_available": cached_exists,
                    "error_message": msg,
                }
            if resp.status_code != 200:
                msg = f"CEDA API returned HTTP {resp.status_code}."
                upsert_source_status(
                    self.source_key,
                    self.source_name,
                    "UNAVAILABLE",
                    True,
                    dataset_category="Historical Mandi Prices & Arrival Quantities",
                    error_message=msg,
                )
                return {
                    "source_key": self.source_key,
                    "source_name": self.source_name,
                    "status": "UNAVAILABLE",
                    "is_configured": True,
                    "connected": False,
                    "error_message": msg,
                }

            payload = resp.json()
            commodities = payload.get("output", {}).get("data", payload.get("commodities", []))
            if not isinstance(commodities, list) or len(commodities) == 0:
                msg = "CEDA API returned 200 OK but no commodities list."
                upsert_source_status(
                    self.source_key,
                    self.source_name,
                    "ERROR",
                    True,
                    dataset_category="Historical Mandi Prices & Arrival Quantities",
                    error_message=msg,
                )
                return {
                    "source_key": self.source_key,
                    "source_name": self.source_name,
                    "status": "ERROR",
                    "is_configured": True,
                    "connected": False,
                    "error_message": msg,
                }

            now = _utc_now()
            upsert_source_status(
                source_key=self.source_key,
                source_name=self.source_name,
                status="CONNECTED",
                is_configured=True,
                last_successful_fetch=now,
                record_count=len(commodities),
                dataset_category="Historical Mandi Prices & Arrival Quantities",
                details={
                    "commodities_count": len(commodities),
                    "docs_url": "https://api.ceda.ashoka.edu.in/documentation/",
                },
                error_message=None,
            )
            return {
                "source_key": self.source_key,
                "source_name": self.source_name,
                "status": "CONNECTED",
                "is_configured": True,
                "connected": True,
                "commodities_count": len(commodities),
                "available_categories": ["commodities", "geographies", "markets", "prices", "quantities"],
                "error_message": None,
            }
        except Exception as exc:
            msg = f"CEDA connection failed: {exc}"
            upsert_source_status(
                self.source_key,
                self.source_name,
                "UNAVAILABLE",
                True,
                dataset_category="Historical Mandi Prices & Arrival Quantities",
                error_message=msg,
            )
            return {
                "source_key": self.source_key,
                "source_name": self.source_name,
                "status": "UNAVAILABLE",
                "is_configured": True,
                "connected": False,
                "error_message": msg,
            }

    def _meta_cache_path(self):
        return RAW_API_DIR / "ceda_meta_cache.json"

    def _load_meta_cache(self) -> Dict[str, Any]:
        p = self._meta_cache_path()
        if p.exists():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_meta_cache(self, meta: Dict[str, Any]) -> None:
        try:
            with open(self._meta_cache_path(), "w", encoding="utf-8") as f:
                json.dump(meta, f)
        except Exception:
            pass

    def get_commodities(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        meta = self._load_meta_cache()
        if not force_refresh and meta.get("commodities"):
            return meta["commodities"]
        resp = _request_with_retry(
            "GET", f"{self.base_url}/agmarknet/commodities", headers=self._headers(), timeout=15
        )
        resp.raise_for_status()
        payload = resp.json()
        raw = payload.get("output", {}).get("data", payload.get("commodities", []))
        parsed = [
            {
                "id": c.get("commodity_id", c.get("id")),
                "name": c.get("commodity_name", c.get("name", "")),
            }
            for c in raw
        ]
        meta["commodities"] = parsed
        self._save_meta_cache(meta)
        return parsed

    def get_geographies(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        meta = self._load_meta_cache()
        if not force_refresh and meta.get("geographies"):
            return meta["geographies"]
        resp = _request_with_retry(
            "GET", f"{self.base_url}/agmarknet/geographies", headers=self._headers(), timeout=15
        )
        resp.raise_for_status()
        payload = resp.json()
        raw = payload.get("output", {}).get("data", payload.get("geographies", []))
        # Live API returns flat list of district dicts; group by census_state_id cleanly
        if raw and "census_state_id" in raw[0]:
            by_state: Dict[int, Dict[str, Any]] = {}
            for row in raw:
                sid = int(row["census_state_id"])
                if sid not in by_state:
                    by_state[sid] = {
                        "state_id": sid,
                        "state_name": row.get("census_state_name", ""),
                        "districts": [],
                    }
                by_state[sid]["districts"].append(
                    {
                        "district_id": int(row["census_district_id"]),
                        "district_name": row.get("census_district_name", ""),
                    }
                )
            parsed = list(by_state.values())
        else:
            parsed = raw
        meta["geographies"] = parsed
        self._save_meta_cache(meta)
        return parsed

    def post_markets(
        self, commodity_id: int, state_id: int, district_id: int, indicator: str = "price"
    ) -> List[Dict[str, Any]]:
        body = {
            "commodity_id": commodity_id,
            "state_id": state_id,
            "district_id": district_id,
            "indicator": indicator,
        }
        resp = _request_with_retry(
            "POST", f"{self.base_url}/agmarknet/markets", headers=self._headers(), json_body=body, timeout=15
        )
        resp.raise_for_status()
        payload = resp.json()
        return payload.get("output", {}).get("data", payload.get("data", []))

    def post_prices(
        self,
        commodity_id: int,
        state_id: int,
        from_date: str,
        to_date: str,
        district_id: Optional[List[int]] = None,
        market_id: Optional[List[int]] = None,
    ) -> List[Dict[str, Any]]:
        body: Dict[str, Any] = {
            "commodity_id": commodity_id,
            "state_id": state_id,
            "from_date": from_date,
            "to_date": to_date,
        }
        if district_id:
            body["district_id"] = district_id
        if market_id:
            body["market_id"] = market_id
        resp = _request_with_retry(
            "POST", f"{self.base_url}/agmarknet/prices", headers=self._headers(), json_body=body, timeout=25
        )
        resp.raise_for_status()
        payload = resp.json()
        return payload.get("output", {}).get("data", payload.get("data", []))

    def post_quantities(
        self,
        commodity_id: int,
        state_id: int,
        from_date: str,
        to_date: str,
        district_id: Optional[List[int]] = None,
        market_id: Optional[List[int]] = None,
    ) -> List[Dict[str, Any]]:
        body: Dict[str, Any] = {
            "commodity_id": commodity_id,
            "state_id": state_id,
            "from_date": from_date,
            "to_date": to_date,
        }
        if district_id:
            body["district_id"] = district_id
        if market_id:
            body["market_id"] = market_id
        resp = _request_with_retry(
            "POST", f"{self.base_url}/agmarknet/quantities", headers=self._headers(), json_body=body, timeout=25
        )
        resp.raise_for_status()
        payload = resp.json()
        return payload.get("output", {}).get("data", payload.get("data", []))

    def fetch_pilot_data(
        self,
        target_state: str = "Andhra Pradesh",
        target_commodities: Optional[List[str]] = None,
        days_back: int = 730,
        force_refresh: bool = False,
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Fetch historical prices + arrivals from CEDA if configured and within quota.
        Respects CEDA's 40 req/hour limit by caching metadata, batching district IDs
        in single queries, and reusing cached raw snapshots when rate-limited.
        """
        if not self.api_key:
            return pd.DataFrame(), {"status": "NOT CONFIGURED", "records": 0}

        raw_path = RAW_API_DIR / "ceda_ap_pilot.csv"
        if raw_path.exists() and not force_refresh:
            age_hours = (time.time() - raw_path.stat().st_mtime) / 3600.0
            if age_hours < 12.0:
                try:
                    cached = pd.read_csv(raw_path)
                    if not cached.empty:
                        return cached, {"status": "CACHED_SNAPSHOT", "records": len(cached)}
                except Exception:
                    pass

        target_commodities = target_commodities or [
            "Tomato",
            "Onion",
            "Groundnut",
            "Dry Chillies",
        ]
        try:
            commodities = self.get_commodities()
            geographies = self.get_geographies()
        except requests.HTTPError as exc:
            if exc.response is not None and exc.response.status_code == 429 and raw_path.exists():
                cached = pd.read_csv(raw_path)
                return cached, {"status": "RATE_LIMITED_CACHE", "records": len(cached)}
            raise

        ap_state = next(
            (g for g in geographies if target_state.lower() in g.get("state_name", "").lower()), None
        )
        if not ap_state:
            return pd.DataFrame(), {"status": "NO_STATE_MATCH", "records": 0}

        state_id = ap_state["state_id"]
        state_name = ap_state["state_name"]
        all_districts = {d["district_id"]: d["district_name"] for d in ap_state.get("districts", [])}
        pilot_keywords = ["kurnool", "anantapur", "guntur", "chittoor", "y.s.r"]
        pilot_districts = {
            did: dname
            for did, dname in all_districts.items()
            if any(k in dname.lower() for k in pilot_keywords)
        }
        district_map = pilot_districts if pilot_districts else all_districts
        district_ids = list(district_map.keys())

        exact_targets = {t.lower() for t in target_commodities}
        matched_commodities = [c for c in commodities if str(c.get("name", "")).lower() in exact_targets]

        # Query 6-month windows spanning 2024-07 through today to avoid timeouts & wasted empty ranges
        today = datetime.now(timezone.utc).date()
        date_windows: List[Tuple[str, str]] = [
            ("2025-01-01", "2025-12-31"),
            ("2024-07-01", "2024-12-31"),
        ]
        if today.year >= 2026:
            date_windows.insert(0, ("2026-01-01", today.isoformat()))

        meta = self._load_meta_cache()
        market_cache: Dict[str, Dict[str, str]] = meta.setdefault("markets", {})

        rows: List[Dict[str, Any]] = []
        rate_limited = False
        for c in matched_commodities[:4]:
            if rate_limited:
                break
            cid = int(c["id"])
            cname = str(c["name"])
            for w_start, w_end in date_windows:
                try:
                    prices = self.post_prices(cid, state_id, w_start, w_end, district_id=district_ids)
                except requests.HTTPError as exc:
                    if exc.response is not None and exc.response.status_code == 429:
                        rate_limited = True
                        break
                    prices = []
                except Exception:
                    prices = []
                if not prices:
                    continue

                qty_lookup: Dict[Tuple[str, int], Optional[float]] = {}
                try:
                    quantities = self.post_quantities(cid, state_id, w_start, w_end, district_id=district_ids)
                    for q in quantities:
                        qd = str(q.get("date", ""))[:10]
                        q_val = q.get("quantity")
                        qty_lookup[(qd, int(q.get("market_id", 0)))] = (
                            float(q_val) * 10.0 if q_val is not None else None
                        )
                except Exception:
                    pass

                # Lazily resolve market names only for districts that actually had price records
                seen_districts = {int(p.get("census_district_id", 0)) for p in prices if p.get("census_district_id")}
                for did in seen_districts:
                    mkey = f"{cid}_{state_id}_{did}"
                    if mkey not in market_cache:
                        try:
                            mkts = self.post_markets(cid, state_id, did, indicator="price")
                            market_cache[mkey] = {str(m["market_id"]): m["market_name"] for m in mkts}
                            self._save_meta_cache(meta)
                        except requests.HTTPError as exc:
                            if exc.response is not None and exc.response.status_code == 429:
                                rate_limited = True
                                break
                        except Exception:
                            market_cache[mkey] = {}

                for p in prices:
                    did = int(p.get("census_district_id", 0))
                    mid = int(p.get("market_id", 0))
                    dstr = str(p.get("date", ""))[:10]
                    mkey = f"{cid}_{state_id}_{did}"
                    mname = market_cache.get(mkey, {}).get(str(mid), f"Market-{mid}")
                    rows.append(
                        {
                            "state": state_name,
                            "district": district_map.get(did, f"District-{did}"),
                            "market": mname,
                            "commodity": cname,
                            "variety": "FAQ",
                            "grade": "FAQ",
                            "arrival_date": dstr,
                            "min_price": p.get("min_price"),
                            "max_price": p.get("max_price"),
                            "modal_price": p.get("modal_price"),
                            "arrival_quantity": qty_lookup.get((dstr, mid)),
                            "source_type": "VERIFIED_SOURCE_DATA",
                            "source_name": "CEDA Agmarknet API",
                        }
                    )

        df = pd.DataFrame(rows)
        if not df.empty:
            df.to_csv(raw_path, index=False)
            latest_obs = str(df["arrival_date"].max())
            upsert_source_status(
                source_key=self.source_key,
                source_name=self.source_name,
                status="RATE_LIMITED" if rate_limited else "CONNECTED",
                is_configured=True,
                last_successful_fetch=_utc_now(),
                latest_observation_date=latest_obs,
                record_count=len(df),
                dataset_category="Historical Mandi Prices & Arrival Quantities",
                details={"raw_snapshot": str(raw_path.name)},
            )
            return df, {"status": "PARTIAL_RATE_LIMITED" if rate_limited else "CONNECTED", "records": len(df)}

        if raw_path.exists():
            cached = pd.read_csv(raw_path)
            return cached, {"status": "RATE_LIMITED_CACHE" if rate_limited else "CACHED_SNAPSHOT", "records": len(cached)}
        return df, {"status": "RATE_LIMITED" if rate_limited else "EMPTY", "records": 0}


class DataGovInConnector:
    """
    Connector for data.gov.in AGMARKNET resources.
    Independently tests primary daily resource (9ef84268-d588-465a-a308-a864a43d0070)
    and variety-wise resource (35985678-0d79-46b4-9ed6-6f13308a1d24).
    """

    source_key = "data_gov_in"
    source_name = "data.gov.in (Current Daily Mandi Prices)"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = (api_key if api_key is not None else settings.data_gov_in_api_key).strip()
        self.daily_resource_id = settings.data_gov_daily_resource_id
        self.variety_resource_id = settings.data_gov_variety_resource_id

    def _headers(self) -> Dict[str, str]:
        return {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MandiMitra/1.0",
        }

    def _check_resource(self, resource_id: str) -> Dict[str, Any]:
        url = f"https://api.data.gov.in/resource/{resource_id}"
        try:
            resp = _request_with_retry(
                "GET",
                url,
                headers=self._headers(),
                params={"api-key": self.api_key, "format": "json", "limit": 5},
                timeout=12,
                retries=1,
            )
            if resp.status_code in (401, 403):
                return {"resource_id": resource_id, "available": False, "error": f"HTTP {resp.status_code} Unauthorized"}
            if resp.status_code == 404:
                return {"resource_id": resource_id, "available": False, "error": "Resource API does not exist (404)"}
            if resp.status_code != 200:
                return {"resource_id": resource_id, "available": False, "error": f"HTTP {resp.status_code}"}
            payload = resp.json()
            records = payload.get("records")
            if isinstance(records, list):
                return {
                    "resource_id": resource_id,
                    "available": True,
                    "sample_count": len(records),
                    "total": payload.get("total"),
                }
            return {
                "resource_id": resource_id,
                "available": False,
                "error": payload.get("message", "No records array returned"),
            }
        except Exception as exc:
            return {"resource_id": resource_id, "available": False, "error": str(exc)}

    def test_connection(self) -> Dict[str, Any]:
        if not self.api_key:
            msg = (
                "DATA_GOV_IN_API_KEY is not configured. Register at https://data.gov.in/ "
                "or upload downloaded CSV/XLSX files in Data Sources."
            )
            upsert_source_status(
                source_key=self.source_key,
                source_name=self.source_name,
                status="NOT CONFIGURED",
                is_configured=False,
                dataset_category="Current Daily Mandi Prices (Fallback CSV/ZIP supported)",
                details={
                    "daily_resource_id": self.daily_resource_id,
                    "variety_resource_id": self.variety_resource_id,
                    "catalog_url": "https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi",
                },
                error_message=msg,
            )
            return {
                "source_key": self.source_key,
                "source_name": self.source_name,
                "status": "NOT CONFIGURED",
                "is_configured": False,
                "connected": False,
                "error_message": msg,
            }

        daily_res = self._check_resource(self.daily_resource_id)
        variety_res = self._check_resource(self.variety_resource_id)
        any_ok = daily_res["available"] or variety_res["available"]
        status = "CONNECTED" if any_ok else "UNAVAILABLE"
        err = None if any_ok else f"Daily: {daily_res.get('error')} | Variety: {variety_res.get('error')}"
        upsert_source_status(
            source_key=self.source_key,
            source_name=self.source_name,
            status=status,
            is_configured=True,
            last_successful_fetch=_utc_now() if any_ok else None,
            dataset_category="Current Daily Mandi Prices",
            details={"daily_resource": daily_res, "variety_resource": variety_res},
            error_message=err,
        )
        return {
            "source_key": self.source_key,
            "source_name": self.source_name,
            "status": status,
            "is_configured": True,
            "connected": any_ok,
            "daily_resource": daily_res,
            "variety_resource": variety_res,
            "error_message": err,
        }

    def fetch_daily_prices(
        self,
        state: Optional[str] = None,
        states: Optional[List[str]] = None,
        limit: int = 1000,
        filter_supported_crops: bool = True,
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        if not self.api_key:
            return pd.DataFrame(), {"status": "NOT CONFIGURED", "records": 0}
        target_states = states or ([state] if state else ["Andhra Pradesh", "Maharashtra"])
        supported_keywords = ("tomato", "onion", "potato", "groundnut", "chilli", "paddy")
        rows = []
        used_rids = set()
        for rid in [self.daily_resource_id, self.variety_resource_id]:
            url = f"https://api.data.gov.in/resource/{rid}"
            got_for_rid = False
            for st in target_states:
                try:
                    resp = _request_with_retry(
                        "GET",
                        url,
                        headers=self._headers(),
                        params={
                            "api-key": self.api_key,
                            "format": "json",
                            "limit": limit,
                            "filters[state]": st,
                        },
                        timeout=18,
                    )
                    if resp.status_code != 200:
                        continue
                    records = resp.json().get("records", [])
                    if not records:
                        continue
                    got_for_rid = True
                    used_rids.add(rid)
                    for r in records:
                        st_val = str(r.get("state") or r.get("State") or "").strip()
                        if st_val.lower() != st.lower():
                            continue
                        comm_val = str(r.get("commodity") or r.get("Commodity") or "")
                        low_c = comm_val.lower()
                        if filter_supported_crops:
                            if (
                                not any(k in low_c for k in supported_keywords)
                                or "capsicum" in low_c
                                or "sweet potato" in low_c
                                or "onion green" in low_c
                            ):
                                continue
                        rows.append(
                            {
                                "state": r.get("state") or r.get("State"),
                                "district": r.get("district") or r.get("District"),
                                "market": r.get("market") or r.get("Market"),
                                "commodity": comm_val,
                                "variety": r.get("variety") or r.get("Variety") or "FAQ",
                                "grade": r.get("grade") or r.get("Grade") or "FAQ",
                                "arrival_date": r.get("arrival_date") or r.get("Arrival_Date"),
                                "min_price": r.get("min_price") or r.get("Min_Price") or r.get("Min_x0020_Price"),
                                "max_price": r.get("max_price") or r.get("Max_Price") or r.get("Max_x0020_Price"),
                                "modal_price": r.get("modal_price") or r.get("Modal_Price") or r.get("Modal_x0020_Price"),
                                "arrival_quantity": None,
                                "source_type": "VERIFIED_SOURCE_DATA",
                                "source_name": f"data.gov.in ({rid[:8]})",
                            }
                        )
                except Exception:
                    continue
            # Prefer daily snapshot resource when it succeeds cleanly
            if got_for_rid and rid == self.daily_resource_id:
                break

        if rows:
            df = pd.DataFrame(rows)
            raw_path = RAW_API_DIR / "datagov_daily_latest.csv"
            df.to_csv(raw_path, index=False)
            raw_date = str(df["arrival_date"].dropna().iloc[0]) if not df["arrival_date"].dropna().empty else None
            latest_obs = raw_date
            if raw_date and "/" in raw_date:
                try:
                    latest_obs = datetime.strptime(raw_date.strip(), "%d/%m/%Y").date().isoformat()
                except Exception:
                    pass
            upsert_source_status(
                source_key=self.source_key,
                source_name=self.source_name,
                status="CONNECTED",
                is_configured=True,
                last_successful_fetch=_utc_now(),
                latest_observation_date=latest_obs,
                record_count=len(df),
                dataset_category="Current Daily Mandi Prices",
                details={"resource_ids": sorted(used_rids), "raw_snapshot": raw_path.name},
            )
            return df, {"status": "CONNECTED", "resource_ids": sorted(used_rids), "records": len(df)}
        return pd.DataFrame(), {"status": "UNAVAILABLE", "records": 0}


class NASAPowerConnector:
    """
    Connector for NASA POWER Temporal Daily Point API (Agroclimatology community).
    No user API key required. Verified endpoint:
    https://power.larc.nasa.gov/api/temporal/daily/point
    """

    source_key = "nasa_power"
    source_name = "NASA POWER Agroclimatology Daily API"
    parameters = ["PRECTOTCORR", "T2M", "T2M_MAX", "T2M_MIN", "RH2M"]

    def __init__(self, base_url: Optional[str] = None):
        self.base_url = (base_url or settings.nasa_power_base_url).strip()

    def fetch_point_daily(
        self, latitude: float, longitude: float, start_date: str, end_date: str
    ) -> Dict[str, Any]:
        """Fetch daily historical weather for YYYYMMDD or YYYY-MM-DD bounds."""
        s = start_date.replace("-", "")
        e = end_date.replace("-", "")
        params = {
            "parameters": ",".join(self.parameters),
            "community": "AG",
            "longitude": round(float(longitude), 4),
            "latitude": round(float(latitude), 4),
            "start": s,
            "end": e,
            "format": "JSON",
        }
        resp = _request_with_retry("GET", self.base_url, params=params, timeout=20, retries=2)
        resp.raise_for_status()
        payload = resp.json()
        param_data = payload.get("properties", {}).get("parameter", {})
        if not param_data:
            raise ValueError("NASA POWER response missing properties.parameter")

        dates = sorted(next(iter(param_data.values())).keys())
        records: List[Dict[str, Any]] = []
        for d in dates:
            iso_d = f"{d[:4]}-{d[4:6]}-{d[6:8]}"

            def _clean_val(key: str) -> Optional[float]:
                val = param_data.get(key, {}).get(d)
                if val is None or float(val) <= -900.0:
                    return None
                return round(float(val), 2)

            rec = {
                "date": iso_d,
                "rainfall_mm": _clean_val("PRECTOTCORR"),
                "temp_avg_c": _clean_val("T2M"),
                "temp_max_c": _clean_val("T2M_MAX"),
                "temp_min_c": _clean_val("T2M_MIN"),
                "humidity_pct": _clean_val("RH2M"),
            }
            # Keep record if at least temperature or rainfall is valid (exclude pure -999 lag days)
            if rec["rainfall_mm"] is not None or rec["temp_avg_c"] is not None:
                records.append(rec)

        return {
            "location": {"latitude": latitude, "longitude": longitude},
            "parameters": self.parameters,
            "records": records,
            "raw_header": payload.get("header", {}),
        }

    def test_connection(self, latitude: float = 15.8281, longitude: float = 78.0373, location_name: str = "Kurnool") -> Dict[str, Any]:
        end_dt = datetime.now(timezone.utc).date()
        start_dt = end_dt - timedelta(days=10)
        try:
            res = self.fetch_point_daily(
                latitude=latitude,
                longitude=longitude,
                start_date=start_dt.strftime("%Y%m%d"),
                end_date=end_dt.strftime("%Y%m%d"),
            )
            records = res["records"]
            latest_obs = records[-1]["date"] if records else None
            now = _utc_now()
            upsert_source_status(
                source_key=self.source_key,
                source_name=self.source_name,
                status="CONNECTED",
                is_configured=True,
                last_successful_fetch=now,
                latest_observation_date=latest_obs,
                record_count=len(records),
                dataset_category="Historical Meteorological Observations (Not Forecast)",
                details={
                    "selected_location": location_name,
                    "latitude": latitude,
                    "longitude": longitude,
                    "parameters": self.parameters,
                    "note": "Historical daily satellite/model weather observations; -999 lag days filtered.",
                },
                error_message=None,
            )
            return {
                "source_key": self.source_key,
                "source_name": self.source_name,
                "status": "CONNECTED",
                "is_configured": True,
                "connected": True,
                "selected_location": location_name,
                "latest_observation_date": latest_obs,
                "parameters": self.parameters,
                "records_received": len(records),
                "error_message": None,
            }
        except Exception as exc:
            msg = f"NASA POWER request failed: {exc}"
            upsert_source_status(
                source_key=self.source_key,
                source_name=self.source_name,
                status="UNAVAILABLE",
                is_configured=True,
                dataset_category="Historical Meteorological Observations",
                details={"selected_location": location_name},
                error_message=msg,
            )
            return {
                "source_key": self.source_key,
                "source_name": self.source_name,
                "status": "UNAVAILABLE",
                "is_configured": True,
                "connected": False,
                "selected_location": location_name,
                "error_message": msg,
            }
