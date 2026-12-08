# Mandi Mitra — Data Sources, Classification & Licensing

## 1. Source Classification Standard

Every market and weather record in Mandi Mitra carries an explicit `source_type` tag:
- `VERIFIED_SOURCE_DATA`: Retrieved and validated from an official external API (CEDA Agmarknet, data.gov.in, or NASA POWER).
- `DOWNLOADED_SOURCE_DATA`: Official AGMARKNET/OGD CSV or ZIP files downloaded locally by the user.
- `USER_UPLOADED_DATA`: User-imported `.csv` or `.xlsx` datasets uploaded through `/api/data/upload`.
- `SIMULATED_DEMO_DATA`: Seeded hackathon fallback dataset (`backend/data/sample/sample_mandi_prices.csv`) and seeded local transport rate cards (`backend/data/sample/transport_rates.json`) used only when live external mandi credentials or uploads are unavailable.

Simulated data is never mixed into verified datasets without tracking `source_type`, and demo-mode forecasts are explicitly capped at `MEDIUM` confidence with clear UI disclosures.

---

## 2. External Data Providers & Actual Licensing Terms

### A. CEDA Agri-Market Data API (Primary Historical Mandi Source)
- **Provider:** Centre for Economic Data and Analysis (CEDA), Ashoka University (serving AGMARKNET data)
- **Portal & Registration:** https://api.ceda.ashoka.edu.in/
- **API Documentation:** https://api.ceda.ashoka.edu.in/documentation/
- **License / Terms:** Governed by Ashoka University / CEDA Data Portal terms of use (email + OTP registration required; provided as-is for research, journalism, civil society, policymaking, and educational analysis with attribution to CEDA and AGMARKNET). No fabricated license is claimed; consult CEDA portal terms before commercial redistribution.
- **Endpoints Used:**
  - `GET /agmarknet/commodities`
  - `GET /agmarknet/geographies`
  - `POST /agmarknet/markets`
  - `POST /agmarknet/prices`
  - `POST /agmarknet/quantities`

### B. Open Government Data Platform India (`data.gov.in`)
- **Provider:** Directorate of Marketing & Inspection (DMI), Ministry of Agriculture and Farmers Welfare, Government of India
- **Catalogs:**
  - Current Daily Price of Various Commodities from Various Markets (Mandi) — Resource ID `9ef84268-d588-465a-a308-a864a43d0070` (https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi)
  - Variety-wise Daily Market Prices Data of Commodity — Resource ID `35985678-0d79-46b4-9ed6-6f13308a1d24` (https://data.gov.in/resource/variety-wise-daily-market-prices-data-commodity)
- **Actual License:** **Government Open Data License – India (GODL)**, Gazette Notification dated February 13, 2017 under NDSAP: https://data.gov.in/government-open-data-license-india
  - Grants a worldwide, royalty-free, non-exclusive license to use, adapt, publish, and create derivative works with mandatory source/license attribution and no implied endorsement.

### C. NASA POWER Agroclimatology Daily API
- **Provider:** NASA Langley Research Center (LaRC) Prediction of Worldwide Energy Resource (POWER) Project
- **Documentation:** https://power.larc.nasa.gov/docs/services/api/temporal/daily/
- **Endpoint:** `https://power.larc.nasa.gov/api/temporal/daily/point` (`community=AG`)
- **Parameters Used:** `PRECTOTCORR` (corrected precipitation, mm/day), `T2M` (2m avg temperature, °C), `T2M_MAX`, `T2M_MIN`, `RH2M` (relative humidity, %)
- **License / Attribution:** NASA open Earth science data (CC0-equivalent public domain access, no API key required). NASA requests standard project acknowledgement (`NASA LaRC POWER Project funded through the NASA Earth Science/Applied Science Program`).
- **Important Constraint:** Provides historical daily meteorological observations (typically with ~2–3 day processing lag marked `-999.0`), NOT future weather forecasts.

### D. Crop Storage & Perishability References
- **Sources Cited:** ICAR-CIPHET (Central Institute of Post-Harvest Engineering and Technology, https://ciphet.res.in/), ICAR-Central Potato Research Institute (CPRI), ICAR-Directorate of Onion and Garlic Research (DOGR), ICAR-Directorate of Groundnut Research, and FCI/ICRIER grain storage norms (https://icar.org.in/).
- **Verified vs Assumed Split:** ICAR moisture limits (Groundnut `7–8%`, Paddy `12–14%`, Dry Chilli `9–11%`) and aggregate post-harvest loss benchmarks (`~12–12.4%` Tomato, `10–42%` Onion depending on structure/season, `4.9–5.7%` Paddy, `4–8%` Dry Chilli, `5–18%` Potato heap vs cold storage) are cited from ICAR guidance. Per-day godown/cold-room charges (`INR/quintal/day`) and fixed horizon loss assumptions are explicitly flagged `cost_is_assumed: true` and editable in the UI.

### E. User-Provided Local Regional Datasets (Project Root CSVs)
Placed in the project root directory and ingested directly without mixing simulated rows into covered `(state, commodity)` pairs:
- `mandi_prices.csv` (`DOWNLOADED_SOURCE_DATA`): 15,836 market records covering `Maharashtra` (`Ahmednagar`, `Nashik`, `Pune`, `Satara`) across `Onion`, `Potato`, and `Tomato` from `2023-01-01` to `2026-11-30` (`arrival_tonnes` converted cleanly `× 10.0` to quintals).
- `weather_rainfall.csv` (`DOWNLOADED_SOURCE_DATA`): 5,720 daily district weather observations (`rainfall_mm`, `temp_max_c`, `temp_min_c`) for `Ahmednagar`, `Nashik`, `Pune`, and `Satara` from `2023-01-01` to `2026-11-30`, merged alongside live NASA POWER observations.
- `mandis_master.csv`: Reference latitude/longitude coordinates for the 4 Maharashtra mandis.
- `transport_costs.csv` (`DOWNLOADED_SOURCE_DATA`): 16 village-to-mandi cost & distance reference routes (`Village_A` near Pune, `Village_B` near Nashik, `Village_C` near Satara, `Village_D` between Pune & Ahmednagar) seeded idempotently into SQLite `transport_rates`.

### F. Transport Rate Cards & Mandi Coordinates
- **Source:** `backend/data/sample/transport_rates.json`, `backend/data/sample/mandi_coordinates.json`, plus `mandis_master.csv` and `transport_costs.csv` above.
- **Classification:** Seeded AP freight/loading/unloading/handling/transit-loss estimates carry `SIMULATED_DEMO_DATA` / `SIMULATED_LOCAL_RATE_CARD` and are editable in SQLite via `/api/transport-rates`. Unmapped inter-mandi pairs approximate road distance as `1.22 × Haversine` (`ROAD_DISTANCE_MULTIPLIER`), clearly marked estimated.
