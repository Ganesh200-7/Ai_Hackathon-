"""Application configuration and environment loading."""
from pathlib import Path
import os
from dotenv import load_dotenv

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

# Load backend/.env first if present, then root .env without overriding already-set env vars
load_dotenv(BACKEND_DIR / ".env", override=False)
load_dotenv(PROJECT_ROOT / ".env", override=False)

DATA_DIR = BACKEND_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
RAW_WEATHER_DIR = RAW_DIR / "weather"
RAW_API_DIR = RAW_DIR / "api"
RAW_UPLOADS_DIR = RAW_DIR / "uploads"
PROCESSED_DIR = DATA_DIR / "processed"
SAMPLE_DIR = DATA_DIR / "sample"
CROP_PROFILES_PATH = DATA_DIR / "crop_profiles" / "crop_profiles.json"
MANDI_COORDS_PATH = SAMPLE_DIR / "mandi_coordinates.json"
TRANSPORT_RATES_PATH = SAMPLE_DIR / "transport_rates.json"
REPORTS_DIR = BACKEND_DIR / "reports"
DOCS_DIR = PROJECT_ROOT / "docs"
DB_PATH = DATA_DIR / "mandi_mitra.db"

for directory in [
    RAW_DIR,
    RAW_WEATHER_DIR,
    RAW_API_DIR,
    RAW_UPLOADS_DIR,
    PROCESSED_DIR,
    SAMPLE_DIR,
    REPORTS_DIR,
    DOCS_DIR,
]:
    directory.mkdir(parents=True, exist_ok=True)


class Settings:
    """Central settings loaded from environment variables (never expose secrets)."""

    ceda_api_key: str = os.getenv("CEDA_API_KEY", "").strip()
    ceda_base_url: str = os.getenv("CEDA_BASE_URL", "https://api.ceda.ashoka.edu.in/v1").strip()
    data_gov_in_api_key: str = os.getenv("DATA_GOV_IN_API_KEY", "").strip()
    data_gov_daily_resource_id: str = "9ef84268-d588-465a-a308-a864a43d0070"
    data_gov_variety_resource_id: str = "35985678-0d79-46b4-9ed6-6f13308a1d24"
    nasa_power_base_url: str = os.getenv(
        "NASA_POWER_BASE_URL",
        "https://power.larc.nasa.gov/api/temporal/daily/point",
    ).strip()
    road_distance_multiplier: float = float(os.getenv("ROAD_DISTANCE_MULTIPLIER", "1.22"))
    default_market_fee_pct: float = float(os.getenv("DEFAULT_MARKET_FEE_PCT", "1.0"))
    default_commission_pct: float = float(os.getenv("DEFAULT_COMMISSION_PCT", "2.0"))

    @property
    def ceda_configured(self) -> bool:
        return bool(self.ceda_api_key)

    @property
    def data_gov_configured(self) -> bool:
        return bool(self.data_gov_in_api_key)


settings = Settings()
