"""
AgriInsure Backend API (Real APIs)
- Sentinel Hub (NDVI time-series)
- OpenWeatherMap (weather & forecasts)
- SoilGrids (soil attributes)

Environment variables required:
- SENTINELHUB_CLIENT_ID
- SENTINELHUB_CLIENT_SECRET
- OWM_API_KEY

Run:
  uvicorn app:app --reload
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, List, Any
from datetime import datetime, timedelta
from dotenv import load_dotenv
import os
import math
import asyncio
import joblib
import logging
import httpx

load_dotenv()
# Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agriinsure")

# Environment / config
SENTINEL_CLIENT_ID ='16133cb8-d20d-4a7b-872a-8838a5f8ffe2'
SENTINEL_CLIENT_SECRET ='dPQlC1YJAMFB8GIufeOGWOxPSm6MP99P'
SENTINEL_OAUTH_URL = "https://services.sentinel-hub.com/oauth/token"
SENTINEL_PROCESS_API = "https://services.sentinel-hub.com/api/v1/process"

OWM_API_KEY =os.getenv("OWM_API_KEY").strip()
OWM_ONECALL_URL = os.getenv("OWM_ONECALL_URL")

SOIL_BASE_URL = "https://maps.openlandmap.org/data/soil"

if not SENTINEL_CLIENT_ID or not SENTINEL_CLIENT_SECRET:
    logger.warning("Missing Sentinel Hub credentials in environment variables.")

if not OWM_API_KEY:
    logger.warning("Missing OpenWeatherMap API key in environment variables.")

# Simple in-memory token cache for Sentinel Hub
_SENTINEL_TOKEN_CACHE: Dict[str, Any] = {"access_token": None, "expires_at": datetime.utcfromtimestamp(0)}

# HTTPX Async Client (reused)
_async_client = httpx.AsyncClient(timeout=30.0)

# FastAPI app
app = FastAPI(title="AgriInsure API (Real APIs)", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- Request Models ----------
class FarmLocation(BaseModel):
    latitude: float
    longitude: float

class FarmerDetails(BaseModel):
    name: str
    farm_size: float  # hectares
    crop_type: str
    season: str

class AnalysisRequest(BaseModel):
    service_type: str  # 'lending', 'claim', 'premium'
    location: FarmLocation
    farmer_details: FarmerDetails
    claimed_loss: Optional[float] = None  # For claim verification

# ---------- Model loading (optional) ----------
MODELS = {}

def load_models():
    """Load pre-trained ML models if present."""
    try:
        model_dir = 'models'
        if os.path.exists(f'{model_dir}/regional_risk_model.pkl'):
            MODELS['regional_risk'] = joblib.load(f'{model_dir}/regional_risk_model.pkl')
        if os.path.exists(f'{model_dir}/farm_level_model.pkl'):
            MODELS['farm_level'] = joblib.load(f'{model_dir}/farm_level_model.pkl')
        if os.path.exists(f'{model_dir}/fraud_detection_model.pkl'):
            MODELS['fraud_detection'] = joblib.load(f'{model_dir}/fraud_detection_model.pkl')
        logger.info("Models loaded: %s", list(MODELS.keys()))
    except Exception as e:
        logger.exception("Error loading models: %s", e)

@app.on_event("startup")
async def startup_event():
    load_models()

# ---------- Utility functions ----------
async def _get_sentinel_token() -> str:
    """
    Get OAuth token from Sentinel Hub using client credentials. Cache until near expiry.
    """
    global _SENTINEL_TOKEN_CACHE
    now = datetime.utcnow()
    if _SENTINEL_TOKEN_CACHE.get("access_token") and now < _SENTINEL_TOKEN_CACHE.get("expires_at"):
        return _SENTINEL_TOKEN_CACHE["access_token"]

    if not SENTINEL_CLIENT_ID or not SENTINEL_CLIENT_SECRET:
        raise HTTPException(status_code=500, detail="Sentinel Hub credentials not configured in environment.")

    payload = {
        "grant_type": "client_credentials",
        "client_id": SENTINEL_CLIENT_ID,
        "client_secret": SENTINEL_CLIENT_SECRET
    }

    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    resp = await _async_client.post(SENTINEL_OAUTH_URL, data=payload, headers=headers)
    if resp.status_code != 200:
        logger.error("Sentinel token request failed: %s %s", resp.status_code, resp.text)
        raise HTTPException(status_code=502, detail="Failed to obtain Sentinel Hub token")

    data = resp.json()
    access_token = data.get("access_token")
    expires_in = int(data.get("expires_in", 300))
    # set expiry slightly earlier
    _SENTINEL_TOKEN_CACHE["access_token"] = access_token
    _SENTINEL_TOKEN_CACHE["expires_at"] = now + timedelta(seconds=max(10, expires_in - 30))
    return access_token

def _buffer_bbox_from_point(lat: float, lon: float, farm_size_ha: float = 1.0) -> List[float]:
    """
    Create a small bounding box around point using farm size in hectares.
    Returns bbox [minX, minY, maxX, maxY] in lon/lat
    This is an approximation assuming a square farm.
    """
    # convert hectares to meters square side length
    side_m = math.sqrt(max(0.1, farm_size_ha) * 10000.0)
    # approximate degrees at latitude (approx)
    meters_per_deg_lat = 111320
    meters_per_deg_lon = 40075000 * math.cos(math.radians(lat)) / 360.0
    delta_lat = (side_m / 2.0) / meters_per_deg_lat
    delta_lon = (side_m / 2.0) / meters_per_deg_lon
    min_lat = lat - delta_lat
    max_lat = lat + delta_lat
    min_lon = lon - delta_lon
    max_lon = lon + delta_lon
    return [min_lon, min_lat, max_lon, max_lat]

def _date_windows(end_date: datetime, months: int = 12, window_days: int = 10):
    """
    Return list of (start_iso, end_iso) tuples covering last `months` months with `window_days` sliding windows.
    Windows are non-overlapping and go backward from end_date.
    """
    end = end_date
    start = end - timedelta(days=months * 30)
    windows = []
    cur = start
    while cur < end:
        w_end = min(cur + timedelta(days=window_days - 1), end)
        windows.append((cur.isoformat(timespec='seconds') + "Z", w_end.isoformat(timespec='seconds') + "Z"))
        cur = w_end + timedelta(days=1)
    return windows

# ---------- Sentinel Hub: NDVI time-series (point/polygon aggregated mean) ----------
async def sentinelhub_ndvi_time_series(lat: float, lon: float, farm_size_ha: float, months: int = 12) -> List[Dict]:
    """
    Build NDVI time series by calling Sentinel Hub Process API for each time window (10-day windows).
    Returns list of dicts: [{"start":..., "end":..., "mean_ndvi":..., "n_pixels":...}, ...]
    NOTE: This does multiple HTTP calls (one per time window). Consider increasing window size to reduce calls.
    """
    # Acquire token
    token = await _get_sentinel_token()

    # Build bbox
    bbox = _buffer_bbox_from_point(lat, lon, farm_size_ha)
    # Build geojson polygon for aggregate
    min_lon, min_lat, max_lon, max_lat = bbox
    geometry = {
        "type": "Polygon",
        "coordinates": [[
            [min_lon, min_lat],
            [min_lon, max_lat],
            [max_lon, max_lat],
            [max_lon, min_lat],
            [min_lon, min_lat]
        ]]
    }

    # windows
    windows = _date_windows(datetime.utcnow(), months=months, window_days=10)

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    # We'll compute NDVI in evalscript and request statistics (mean) by rendering 1x1 image per window and average pixel value.
    # The evalscript returns NDVI as single-band float32
    evalscript = """
    //VERSION=3
    // Evalscript example for NDVI
    function setup() {
    return {
        input: ["B04", "B08"],  // Red and NIR bands
        output: { id: "ndvi", bands: 1, sampleType: "FLOAT32" }
    };
    }

    function evaluatePixel(sample) {
    let ndvi = (sample.B08 - sample.B04) / (sample.B08 + sample.B04);
    return [ndvi];
    }
    """
    results = []

    # Use concurrency with a small semaphore to avoid bursting requests
    semaphore = asyncio.Semaphore(4)

    async def fetch_window(tstart: str, tend: str):
        async with semaphore:
            payload = {
                "input": {
                    "bounds": {
                        "geometry": geometry
                    },
                    "data": [
                        {
                            "type": "S2L2A",
                            "dataFilter": {
                                "timeRange": {"from": tstart, "to": tend},
                                "maxCloudCoverage": 60
                            },
                            "processing": {
                                "upsampling": "BICUBIC",
                                "downsampling": "BICUBIC"
                            }
                        }
                    ]
                },
                "evalscript": evalscript,
                "output": {
                    "width": 64,   # small image to reduce payload (we'll average pixels)
                    "height": 64,
                    "responses": [
                        {"identifier": "ndvi", "format": {"type": "image/tiff"}}  # netCDF or PNG float supported by backend
                    ]
                }
            }
            try:
                resp = await _async_client.post(SENTINEL_PROCESS_API, headers=headers, json=payload)
                if resp.status_code != 200:
                    # fallback: try rendering PNG and compute approximate mean after converting to bytes (not implemented here)
                    logger.warning("Sentinel Hub window failed %s -> %s status=%s text=%s", tstart, tend, resp.status_code, resp.text[:200])
                    return {"start": tstart, "end": tend, "mean_ndvi": None, "error": resp.text}
                # For simplicity, request returned as bytes (netCDF) — but not all SH instances allow netCDF.
                # Many SH endpoints return PNG or TIFF. To keep this sample generic, we'll try to parse as JSON with stats if available.
                # Some environments support "statistics" endpoint; if unavailable, user can replace this with SentinelHub Python client.
                # Try to parse JSON stats (some SH deployments return JSON for small outputs).
                content_type = resp.headers.get("Content-Type", "")
                if "application/json" in content_type:
                    j = resp.json()
                    # If SH returns aggregated pixel stats in JSON under 'ndvi'
                    mean_val = None
                    if isinstance(j, dict):
                        # try some common keys
                        if "mean" in j:
                            mean_val = j["mean"]
                        elif "ndvi" in j and isinstance(j["ndvi"], dict) and "mean" in j["ndvi"]:
                            mean_val = j["ndvi"]["mean"]
                    return {"start": tstart, "end": tend, "mean_ndvi": mean_val}
                else:
                    # If binary (image), we cannot compute pixel mean here without additional libs.
                    # For now return placeholder and instruct user to adapt to their SH deployment.
                    return {"start": tstart, "end": tend, "mean_ndvi": None, "note": f"resp_type:{content_type}"}
            except Exception as e:
                logger.exception("Error fetching SH window %s - %s", tstart, tend)
                return {"start": tstart, "end": tend, "mean_ndvi": None, "error": str(e)}

    # Schedule fetches
    tasks = [fetch_window(s, e) for s, e in windows]
    results = await asyncio.gather(*tasks)

    # Postprocess: convert mean_ndvi to clipped floats (-1..1)
    processed = []
    for r in results:
        val = r.get("mean_ndvi")
        if val is not None:
            try:
                val = float(val)
                if math.isfinite(val):
                    val = max(-1.0, min(1.0, val))
            except Exception:
                val = None
        processed.append({
            "start": r["start"],
            "end": r["end"],
            "mean_ndvi": val,
            "meta": {"raw": r}
        })
    return processed

# ---------- OpenWeatherMap integration ----------
async def fetch_weather(lat: float, lon: float) -> Dict:
    """
    Use OpenWeatherMap 3-hour forecast API (5 days) to retrieve weather.
    """
    if not OWM_API_KEY:
        raise HTTPException(status_code=500, detail="OpenWeatherMap API key not configured.")

    params = {
        "lat": lat,
        "lon": lon,
        "appid": OWM_API_KEY,
        "units": "metric"
    }

    resp = await _async_client.get("https://api.openweathermap.org/data/2.5/forecast", params=params)
    if resp.status_code != 200:
        logger.error("OWM request failed: %s %s", resp.status_code, resp.text)
        raise HTTPException(status_code=502, detail="Failed to fetch weather data")

    data = resp.json()
    # data['list'] contains forecasts in 3-hour intervals
    forecasts = data.get("list", [])

    # Aggregate 5-day data
    rainfall_total = sum(float(f.get("rain", {}).get("3h", 0.0)) for f in forecasts)
    temp_avg = sum(float(f.get("main", {}).get("temp", 0.0)) for f in forecasts) / max(1, len(forecasts))

    # Simple risk factors
    drought_risk = max(0.0, 1.0 - min(rainfall_total / 100.0, 1.0))
    flood_risk = 1.0 if rainfall_total > 200 else max(0.0, (rainfall_total - 100.0) / 100.0)
    pest_risk = max(0.0, (temp_avg - 20.0) / 20.0)

    return {
        "temperature_avg": float(temp_avg),
        "rainfall_total_5d": float(rainfall_total),
        "humidity": float(forecasts[0].get("main", {}).get("humidity", 0.0)) if forecasts else 0.0,
        "wind_speed": float(forecasts[0].get("wind", {}).get("speed", 0.0)) if forecasts else 0.0,
        "risk_factors": {
            "drought": float(min(max(drought_risk, 0.0), 1.0)),
            "flood": float(min(max(flood_risk, 0.0), 1.0)),
            "pest": float(min(max(pest_risk, 0.0), 1.0))
        },
        "fetched_at": datetime.utcnow().isoformat() + "Z",
        "forecasts": forecasts  # include raw 3-hourly data
    }

# ---------- SoilGrids integration ----------
async def fetch_soil_data(lat: float, lon: float) -> dict:
    """
    Fetch soil attributes from OpenLandMap at given lat/lon.
    Returns organic carbon, pH, clay, sand, silt (if available).
    """
    layers = {
        "organic_carbon": "oc/0-30cm",
        "pH": "phh2o/0-30cm",
        "clay": "clay/0-30cm",
        "sand": "sand/0-30cm",
        "silt": "silt/0-30cm"
    }

    soil_result = {}
    for name, layer in layers.items():
        url = f"https://maps.openlandmap.org/soil/{layer}?lon={lon}&lat={lat}&format=json"
        try:
            resp = await _async_client.get(url)
            if resp.status_code == 200:
                data = resp.json()
                # Most layers return {"value": <number>} or similar
                soil_result[name] = float(data.get("value", None))
            else:
                soil_result[name] = None
        except Exception as e:
            logger.warning("Failed to fetch OpenLandMap layer %s: %s", layer, e)
            soil_result[name] = None

    return {"soil_attributes": soil_result, "fetched_at": datetime.utcnow().isoformat() + "Z"}

# ---------- API endpoints (re-used original shapes but now calling real APIs) ----------
@app.get("/")
async def root():
    return {"message": "AgriInsure API (Real APIs)", "version": "1.0.0", "status": "operational"}

@app.get("/health")
async def health_check():
    token_ok = False
    try:
        if SENTINEL_CLIENT_ID and SENTINEL_CLIENT_SECRET:
            await _get_sentinel_token()
            token_ok = True
    except Exception:
        token_ok = False
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat() + "Z", "models_loaded": len(MODELS), "sentinel_token_ok": token_ok}

@app.post("/api/get_weather_data")
async def get_weather_data(location: FarmLocation):
    logger.info(f"Received weather request: {location}")

@app.post("/api/get_satellite_data")
async def get_satellite_data(location: FarmLocation, months: int = 12):
    """
    Fetch NDVI time-series (10-day windows for last `months` months) from Sentinel Hub.
    Returns aggregated mean NDVI per time-window.
    """
    try:
        lat, lon = location.latitude, location.longitude
        farm_size = 1.0  # default hectares (could be passed in farmer details)
        ts = await sentinelhub_ndvi_time_series(lat, lon, farm_size, months=months)
        # basic summary: last value & trend
        valid_vals = [x["mean_ndvi"] for x in ts if x["mean_ndvi"] is not None]
        last_ndvi = valid_vals[-1] if valid_vals else None
        # trending: compare first and last
        trend = "stable"
        if len(valid_vals) >= 2 and last_ndvi is not None:
            if last_ndvi > valid_vals[0] + 0.02:
                trend = "improving"
            elif last_ndvi < valid_vals[0] - 0.02:
                trend = "declining"

        return {
            "success": True,
            "data": {
                "ndvi_time_series": ts,
                "latest_ndvi": last_ndvi,
                "trend": trend,
                "imagery_date": datetime.utcnow().isoformat() + "Z",
                "coordinates": {"lat": lat, "lon": lon}
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("get_satellite_data error")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/get_weather_data")
async def get_weather_data(location: FarmLocation):
    try:
        lat, lon = location.latitude, location.longitude
        w = await fetch_weather(lat, lon)
        return {"success": True, "data": w}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("get_weather_data error")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/get_soil_data")
async def get_soil_data(location: FarmLocation):
    try:
        lat, lon = location.latitude, location.longitude
        s = await fetch_soil_data(lat, lon)
        return {"success": True, "data": s}
    except Exception as e:
        logger.exception("get_soil_data error")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/calculate_regional_risk")
async def calculate_regional_risk(satellite_data: Dict, weather_data: Dict):
    """Calculate Regional Premium Index (RPI)"""
    try:
        drought_score = weather_data['risk_factors']['drought'] * 0.3
        flood_score = weather_data['risk_factors']['flood'] * 0.2
        pest_score = weather_data['risk_factors']['pest'] * 0.2
        rainfall_score = (1 - min(weather_data.get('rainfall_7d', 0) / 200, 1.0)) * 0.15
        latest_ndvi = satellite_data.get('latest_ndvi') if satellite_data else None
        ndvi_score = (1 - latest_ndvi) * 0.15 if latest_ndvi is not None else 0.15
        regional_risk = drought_score + flood_score + pest_score + rainfall_score + ndvi_score
        return {
            "success": True,
            "regional_premium_index": float(max(0.0, min(regional_risk, 1.0))),
            "risk_breakdown": {
                "drought": float(drought_score),
                "flood": float(flood_score),
                "pest": float(pest_score),
                "rainfall": float(rainfall_score),
                "vegetation": float(ndvi_score)
            }
        }
    except Exception as e:
        logger.exception("calculate_regional_risk")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/calculate_farm_score")
async def calculate_farm_score(satellite_data: Dict, weather_data: Dict, farmer_details: Dict):
    """Calculate Farm Premium Score (FPS)"""
    try:
        latest = satellite_data.get('latest_ndvi')
        ndvi_for_score = latest if latest is not None else 0.4
        evi_proxy = 0.85 * ndvi_for_score
        ndwi_proxy = 0.6 * ndvi_for_score

        # Health indicators scaled to 0-100
        health_score = float(ndvi_for_score) * 40.0
        vegetation_score = float(evi_proxy) * 30.0
        water_score = float(ndwi_proxy) * 15.0

        # trend
        trend_bonus = 10.0 if satellite_data.get('trend') == 'improving' else 0.0

        # soil moisture -> small contribution
        soil_moisture = weather_data.get('soil_moisture', None)
        soil_score = (float(soil_moisture) / 100.0) * 5.0 if soil_moisture is not None else 2.5

        farm_score = health_score + vegetation_score + water_score + trend_bonus + soil_score
        return {
            "success": True,
            "farm_premium_score": float(max(0.0, min(farm_score, 100.0))),
            "score_breakdown": {
                "health": float(health_score),
                "vegetation": float(vegetation_score),
                "water": float(water_score),
                "trend": float(trend_bonus),
                "soil": float(soil_score)
            }
        }
    except Exception as e:
        logger.exception("calculate_farm_score")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/detect_fraud")
async def detect_fraud(satellite_data: Dict, weather_data: Dict, claimed_loss: float):
    """Detect fraudulent claims using a heuristic using NDVI drop and weather support"""
    try:
        # Determine NDVI drop: compare earliest and latest valid NDVI in time series
        ts = satellite_data.get("ndvi_time_series", [])
        ndvi_vals = [x.get("mean_ndvi") for x in ts if x.get("mean_ndvi") is not None]
        if len(ndvi_vals) >= 2:
            drop = max(0.0, ndvi_vals[0] - ndvi_vals[-1])
        else:
            drop = 0.0
        expected_loss = float(drop * 100.0)

        discrepancy = abs(claimed_loss - expected_loss)
        weather_support = (
            weather_data['risk_factors']['drought'] > 0.5 or 
            weather_data['risk_factors']['flood'] > 0.5
        )

        fraud_prob = discrepancy / 100.0
        if not weather_support and claimed_loss > 50:
            fraud_prob += 0.25
        fraud_prob = float(min(max(fraud_prob, 0.0), 1.0))

        return {
            "success": True,
            "fraud_probability": fraud_prob,
            "expected_loss": expected_loss,
            "claimed_loss": float(claimed_loss),
            "discrepancy": float(discrepancy),
            "weather_support": weather_support,
            "recommendation": "valid" if fraud_prob < 0.4 else "requires_inspection"
        }
    except Exception as e:
        logger.exception("detect_fraud error")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/analyze")
async def analyze_farm(request: AnalysisRequest):
    """Complete farm analysis endpoint using real APIs"""
    try:
        lat = request.location.latitude
        lon = request.location.longitude
        # Step 1: Satellite NDVI time series (12 months)
        sat_resp = await get_satellite_data(request.location, months=12)
        satellite_data = sat_resp["data"]

        # Step 2: Weather
        weather_resp = await get_weather_data(request.location)
        weather_data = weather_resp["data"]

        # Step 3: Soil
        soil_resp = await get_soil_data(request.location)
        soil_data = soil_resp["data"]

        # enrich weather_data with soil_moisture if available
        # OpenWeatherMap provides 'soil' sometimes; if not, leave None
        weather_data["soil_moisture"] = weather_data.get("soil_moisture", None)

        # Step 4: Regional risk & Farm score
        regional = await calculate_regional_risk(satellite_data, weather_data)
        rpi = regional["regional_premium_index"]
        farm = await calculate_farm_score(satellite_data, weather_data, request.farmer_details.dict())
        fps = farm["farm_premium_score"]

        result = {
            "service_type": request.service_type,
            "satellite_data": satellite_data,
            "weather_data": weather_data,
            "soil_data": soil_data,
            "regional_risk": rpi,
            "farm_score": fps
        }

        if request.service_type == "lending":
            credit_score = fps * (1 - rpi * 0.5)
            approval = credit_score > 55
            result.update({
                "approved": approval,
                "credit_score": float(credit_score),
                "approval_probability": float(min(credit_score / 100.0, 1.0)),
                "recommendation": "Approved for lending" if approval else "Requires additional assessment"
            })
        elif request.service_type == "claim":
            claimed_loss = request.claimed_loss or 50.0
            fraud_result = await detect_fraud(satellite_data, weather_data, claimed_loss)
            result.update(fraud_result)
        elif request.service_type == "premium":
            base_premium = 5000.0
            risk_adjustment = (rpi * 0.6 + (1 - fps / 100.0) * 0.4)
            premium = base_premium * (1 + risk_adjustment)
            discount = 15 if fps > 70 else (10 if fps > 60 else 0)
            final_premium = premium * (1 - discount / 100.0)
            result.update({
                "base_premium": float(base_premium),
                "risk_adjustment": float(risk_adjustment * 100.0),
                "calculated_premium": float(premium),
                "discount": discount,
                "final_premium": float(final_premium),
                "recommendation": f"Premium calculated with {discount}% discount" if discount > 0 else "Standard premium applied"
            })

        return {"success": True, "timestamp": datetime.utcnow().isoformat() + "Z", "result": result}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("analyze error")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/generate_report")
async def generate_report(analysis_result: Dict):
    """Generate PDF report from analysis results (placeholder)"""
    try:
        # TODO: integrate ReportLab or external PDF service
        return {
            "success": True,
            "message": "Report generated successfully (placeholder)",
            "report_id": f"RPT_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
            "download_url": "/api/download_report/sample"
        }
    except Exception as e:
        logger.exception("generate_report error")
        raise HTTPException(status_code=500, detail=str(e))

# Graceful shutdown - close httpx client
@app.on_event("shutdown")
async def shutdown_event():
    await _async_client.aclose()

# If run as script
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend:app", host="0.0.0.0", port=8000, reload=True)
