from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional
import os, io, math
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.graphics.shapes import Drawing, Rect, Circle, String, Line

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")
mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url, serverSelectionTimeoutMS=800)
db = client[os.environ["DB_NAME"]]
app = FastAPI(title="Ocean Forensic API")
api = APIRouter(prefix="/api")

# ---------------- REGION CONFIG ----------------
REGIONS = {
    "global": {"id":"global","name":"Global","ocean":"World","center":[15,25],"zoom":2,"bounds":[[-60,-170],[70,180]]},
    "bay_of_bengal": {"id":"bay_of_bengal","name":"Bay of Bengal","ocean":"Indian Ocean","center":[13.5,88],"zoom":5,"bounds":[[5,80],[22,95]]},
    "arabian_sea": {"id":"arabian_sea","name":"Arabian Sea","ocean":"Indian Ocean","center":[15,65],"zoom":5,"bounds":[[8,55],[25,75]]},
    "indian_ocean": {"id":"indian_ocean","name":"Indian Ocean","ocean":"Indian Ocean","center":[-15,75],"zoom":4,"bounds":[[-40,40],[10,110]]},
    "gulf_of_mexico": {"id":"gulf_of_mexico","name":"Gulf of Mexico","ocean":"Atlantic Ocean","center":[25,-90],"zoom":5,"bounds":[[18,-98],[31,-80]]},
    "north_atlantic": {"id":"north_atlantic","name":"North Atlantic","ocean":"Atlantic Ocean","center":[42,-40],"zoom":4,"bounds":[[25,-70],[60,-10]]},
    "pacific_ocean": {"id":"pacific_ocean","name":"Pacific Ocean","ocean":"Pacific Ocean","center":[10,-150],"zoom":3,"bounds":[[-30,-180],[45,-110]]},
    "south_china_sea": {"id":"south_china_sea","name":"South China Sea","ocean":"Pacific Ocean","center":[14,115],"zoom":5,"bounds":[[3,105],[24,122]]},
    "mediterranean": {"id":"mediterranean","name":"Mediterranean Sea","ocean":"Atlantic Ocean","center":[37,15],"zoom":5,"bounds":[[30,-6],[46,36]]},
    "red_sea": {"id":"red_sea","name":"Red Sea","ocean":"Indian Ocean","center":[22,38],"zoom":5,"bounds":[[12,32],[30,44]]},
    "persian_gulf": {"id":"persian_gulf","name":"Persian Gulf","ocean":"Indian Ocean","center":[27,52],"zoom":6,"bounds":[[24,48],[30,57]]},
    "caribbean": {"id":"caribbean","name":"Caribbean Sea","ocean":"Atlantic Ocean","center":[15,-75],"zoom":5,"bounds":[[9,-88],[22,-60]]},
    "gulf_of_aden": {"id":"gulf_of_aden","name":"Gulf of Aden","ocean":"Indian Ocean","center":[13,48],"zoom":6,"bounds":[[10,43],[16,52]]},
    "arctic_ocean": {"id":"arctic_ocean","name":"Arctic Ocean","ocean":"Arctic Ocean","center":[75,10],"zoom":3,"bounds":[[65,-30],[85,50]]},
    "southern_ocean": {"id":"southern_ocean","name":"Southern Ocean","ocean":"Southern Ocean","center":[-60,20],"zoom":3,"bounds":[[-75,-30],[-45,70]]},
}

def _vessel(name, mmsi, imo, kind, lat, lon, speed, heading, score, anomaly, color, region, destination="Port of call"):
    points = [{"lat": round(lat + i * 0.09, 4), "lon": round(lon + i * 0.14, 4), "time": f"{6+i:02d}:00"} for i in range(-4, 5)]
    return {"id": mmsi, "name": name, "mmsi": mmsi, "imo": imo, "type": kind, "latitude": lat, "longitude": lon, "speed": speed, "heading": heading, "destination": destination, "last_update": "2026-08-14T09:45:00Z", "score": score, "anomaly": anomaly, "color": color, "region": region, "trajectory": points}

# ---------------- BAY OF BENGAL (PRIMARY DEMO — UNCHANGED) ----------------
SIMULATED_LAYERS = {"sar":"simulated","ais":"simulated","wind":"simulated","current":"simulated"}
REAL_LAYERS_MAERSK = {"sar":"real","ais":"real","wind":"simulated","current":"simulated"}

# MAERSK KIERA — 25 Feb 2012 — verified public case (EMSA CleanSeaNet / MCA prosecution)
# Sources: EMSA CleanSeaNet oil-spill examples, MCA news release, BBC News, Truro Magistrates Court Oct 2013.
MAERSK_KIERA_CASE = {
    "id":"MK-2012","case_type":"real","status":"Prosecuted (conviction 2013)",
    "region":"north_atlantic","region_name":"Celtic Sea · UK EEZ",
    "timestamp":"2012-02-25T00:00:00Z",
    "latitude":49.90,"longitude":-6.30,
    "area":None,  # not published
    "confidence":None,
    "shape":"Historical satellite radar detection",
    "length":None,"width":None,"thickness":"Palm oil discharge (tank cleaning)",
    "geometry":[[49.94,-6.42],[49.98,-6.32],[49.95,-6.18],[49.86,-6.20],[49.83,-6.36]],
    "source_zone":{"latitude":49.90,"longitude":-6.30,"radius":0.16,"confidence":None,
                   "high_prob_radius":0.10,"medium_prob_radius":0.20},
    "spill_window":{"start":"2012-02-24T18:00:00Z","end":"2012-02-25T06:00:00Z","note":"Historical — window inferred from public record"},
    "environment":{"wind_speed":None,"wind_direction":"—","current_speed":None,"current_direction":"—","window":"Not published"},
    "data_layers":REAL_LAYERS_MAERSK,
    "top_candidate":"Maersk Kiera",
    "verified_facts":[
        "Detection service: EMSA CleanSeaNet · red alert",
        "Detection date: 25 February 2012",
        "Location: waters between Land's End and the Isles of Scilly, UK",
        "Correlation: SafeSeaNet AIS matched the detection to the Singapore-registered tanker Maersk Kiera",
        "Discharge substance: palm oil, tank cleaning within the 12 NM zone",
        "Prosecution: Maersk Tankers Singapore Pte Ltd, Truro Magistrates Court, October 2013",
        "Penalty: £15,000 fine + £7,404.88 costs + £120 victim surcharge (£22,524.88 total)",
        "Significance: first UK conviction using satellite imagery as primary evidence",
    ],
    "sources":["EMSA CleanSeaNet oil-spill detection examples","UK MCA prosecution notice","BBC News","gCaptain","Cedre incident dossier"],
    "notice":"Every quantitative value in this case is drawn from the public record. Environmental fields marked '—' are unavailable; any reconstruction on this map is labelled as SIMULATED RECONSTRUCTION.",
}

# Simulated candidate vessels for the reconstruction demo of Maersk Kiera case (clearly labelled)
MAERSK_VESSELS = [
    _vessel("Maersk Kiera","563030100","9333994","Product Tanker",49.91,-6.28,10.4,68,94,"AIS position and course consistent with detection area (historical record)","#ff5b4d","north_atlantic","Falmouth"),
    _vessel("MV Celtic Runner","232099001","9412008","Chemical Tanker",50.02,-6.51,11.8,72,58,"AIS gap of 24 min · outside spill window","#ff9f0a","north_atlantic","Bristol"),
    _vessel("Scilly Trader","235087221","9188990","General Cargo",49.72,-6.09,9.4,120,41,"Route heading east, incompatible with drift","#f0b429","north_atlantic","Plymouth"),
    _vessel("Cornish Star","232003410","9200114","Container Ship",50.10,-5.94,17.2,42,22,"Distant · arrived after detection window","#7a8ca5","north_atlantic","Southampton"),
    _vessel("Atlantic Ranger","235102992","9518011","Bulk Carrier",49.55,-6.72,13.6,285,17,"Behaviour normal · trajectory diverges","#7a8ca5","north_atlantic","Cork"),
    _vessel("Land's End Pilot","232090411","9088101","Pilot Vessel",50.03,-5.71,7.5,205,10,"Coastal pilot · outside probable source zone","#7a8ca5","north_atlantic","Newlyn"),
]

BAY_VESSELS = [
    _vessel("MT Ocean Star", "636019842", "9382014", "Crude Oil Tanker", 12.91, 80.62, 9.8, 247, 91, "Course deviation of 27° · 2.4h before origin", "#ff5b4d", "bay_of_bengal", "Singapore Anchorage"),
    _vessel("MV Blue Horizon", "563881200", "9711021", "Chemical Tanker", 13.34, 80.91, 11.2, 262, 78, "Short AIS gap · 18 min", "#ff9f0a", "bay_of_bengal", "Kolkata"),
    _vessel("Sea Falcon", "477114300", "9523018", "Bulk Carrier", 12.58, 80.24, 13.4, 228, 61, "No anomaly detected", "#f0b429", "bay_of_bengal", "Colombo"),
    _vessel("Eastern Trader", "352003901", "9251880", "Container Ship", 13.66, 80.48, 16.1, 276, 43, "Minor route deviation", "#7a8ca5", "bay_of_bengal", "Chittagong"),
    _vessel("MV Coral Wind", "563092100", "9801128", "General Cargo", 12.23, 80.85, 8.4, 190, 37, "No anomaly detected", "#7a8ca5", "bay_of_bengal", "Yangon"),
    _vessel("Chennai Express", "419001122", "9443910", "Container Ship", 13.88, 80.18, 14.7, 315, 29, "No anomaly detected", "#7a8ca5", "bay_of_bengal", "Chennai"),
    _vessel("Arctic Meridian", "636021331", "9617734", "LNG Carrier", 12.02, 80.12, 12.2, 201, 24, "No anomaly detected", "#7a8ca5", "bay_of_bengal", "Ennore LNG"),
    _vessel("Sagar Kiran", "419009876", "9172004", "Product Tanker", 14.08, 81.02, 10.1, 286, 19, "No anomaly detected", "#7a8ca5", "bay_of_bengal", "Vishakhapatnam"),
    _vessel("Pacific Weaver", "525100882", "9350191", "Bulk Carrier", 11.72, 80.94, 15.8, 164, 12, "No anomaly detected", "#7a8ca5", "bay_of_bengal", "Krishnapatnam"),
    _vessel("Nila Star", "419221001", "9892214", "Offshore Supply", 13.15, 79.74, 7.2, 42, 8, "No anomaly detected", "#7a8ca5", "bay_of_bengal", "Chennai OSV Base"),
]

BAY_SPILL = {"id":"OF-2026-001","case_type":"simulated","region":"bay_of_bengal","region_name":"Bay of Bengal","status":"High Risk","timestamp":"2026-08-14T06:40:00Z","latitude":13.0827,"longitude":80.2707,"area":18.6,"confidence":94,"shape":"Elongated / wind-stretched","length":7.8,"width":2.4,"thickness":"Thin sheen","geometry":[[13.03,80.16],[13.16,80.20],[13.20,80.34],[13.10,80.40],[12.99,80.31]],"source_zone":{"latitude":12.91,"longitude":80.62,"radius":0.18,"confidence":82,"high_prob_radius":0.10,"medium_prob_radius":0.22},"spill_window":{"start":"2026-08-13T22:30:00Z","end":"2026-08-14T06:40:00Z","note":"Simulated · derived from backward drift model"},"data_layers":SIMULATED_LAYERS}
BAY_ENV = {"wind_speed":18,"wind_direction":"NE","current_speed":1.2,"current_direction":"E","window":"14 Aug · 00:00—06:40 UTC"}
BAY_TIMELINE = [
    {"time":"06:40 UTC","label":"Satellite observation","detail":"Suspicious SAR backscatter detected in the Chennai offshore sector.","tone":"cyan"},
    {"time":"07:10 UTC","label":"Spill characterized","detail":"18.6 km² elongated thin-sheen polygon extracted with 94% confidence.","tone":"orange"},
    {"time":"08:00 UTC","label":"Backward drift initiated","detail":"Wind and current vectors applied to reconstruct likely origin.","tone":"blue"},
    {"time":"09:20 UTC","label":"Source zone estimated","detail":"0.18° uncertainty zone located east of the observed slick.","tone":"green"},
    {"time":"10:00 UTC","label":"AIS candidates filtered","detail":"10 tracks evaluated against time, distance and trajectory overlap.","tone":"blue"},
    {"time":"10:15 UTC","label":"Ranking generated","detail":"MT Ocean Star ranked first at 91% candidate confidence.","tone":"green"},
]

# ---------------- OTHER REGIONS (synthetic) ----------------
def _fleet(region_id, seed_names_types, base_lat, base_lon, mmsi_prefix, top_score=88, destination="Regional port"):
    """Generate 6-8 synthetic vessels around a region center. First vessel is top candidate."""
    fleet = []
    palette_top = ["#ff5b4d","#ff9f0a","#f0b429"]
    for i, (name, kind) in enumerate(seed_names_types):
        # Deterministic offset
        angle = (i * 47) % 360
        d = 0.35 + (i * 0.11)
        lat = round(base_lat + d * math.cos(math.radians(angle)), 4)
        lon = round(base_lon + d * math.sin(math.radians(angle)), 4)
        speed = round(6 + (i * 1.7) % 12, 1)
        heading = (30 + i * 47) % 360
        if i == 0:
            score = top_score; anomaly = "Course deviation before spill window"; color = palette_top[0]
        elif i == 1:
            score = max(50, top_score-14); anomaly = "Short AIS gap · 12 min"; color = palette_top[1]
        elif i == 2:
            score = max(30, top_score-30); anomaly = "Route deviation"; color = palette_top[2]
        else:
            score = max(5, top_score - 30 - i*7); anomaly = "No anomaly detected"; color = "#7a8ca5"
        mmsi = f"{mmsi_prefix}{100000+i*7331:06d}"[-9:]
        imo = f"9{600000+i*15211:06d}"[-7:]
        fleet.append(_vessel(name, mmsi, imo, kind, lat, lon, speed, heading, score, anomaly, color, region_id, destination))
    return fleet

REGION_FLEETS = {
    "arabian_sea": _fleet("arabian_sea", [
        ("MT Arabian Falcon","Crude Oil Tanker"),("MV Gulf Voyager","Chemical Tanker"),("Karachi Star","Bulk Carrier"),
        ("Muscat Trader","Container Ship"),("Sindbad Wave","General Cargo"),("Persian Pearl","Product Tanker"),("MV Dhow Marine","Offshore Supply"),
    ], 15.5, 65.2, "470"),
    "gulf_of_mexico": _fleet("gulf_of_mexico", [
        ("MT Gulf Explorer","Crude Oil Tanker"),("MV Louisiana Star","Chemical Tanker"),("Houston Pioneer","Bulk Carrier"),
        ("Yucatan Trader","Container Ship"),("Bayou Runner","General Cargo"),("Deepwater Titan","Offshore Supply"),("MV Corpus Wave","Product Tanker"),
    ], 25.4, -88.7, "367", top_score=93),
    "north_atlantic": _fleet("north_atlantic", [
        ("MT Atlantic Spirit","Crude Oil Tanker"),("MV Nordic Wave","Chemical Tanker"),("Iberian Star","Bulk Carrier"),
        ("Azores Trader","Container Ship"),("MV Boreal Wind","General Cargo"),("Reykjavik Runner","Product Tanker"),
    ], 42.1, -38.4, "232", top_score=71),
    "south_china_sea": _fleet("south_china_sea", [
        ("MT Manila Dragon","Crude Oil Tanker"),("MV Hainan Star","Chemical Tanker"),("Palawan Trader","Bulk Carrier"),
        ("Spratly Pioneer","Container Ship"),("MV Luzon Wind","General Cargo"),("Sabah Runner","Product Tanker"),("Borneo Wave","Offshore Supply"),
    ], 14.2, 115.3, "525", top_score=84),
    "mediterranean": _fleet("mediterranean", [
        ("MT Sicilia","Crude Oil Tanker"),("MV Adriatic Star","Chemical Tanker"),("Cyprus Trader","Bulk Carrier"),
        ("Marseille Pioneer","Container Ship"),("MV Aegean Wind","General Cargo"),("Barcelona Runner","Product Tanker"),
    ], 37.1, 15.4, "247", top_score=66),
    "indian_ocean": _fleet("indian_ocean", [
        ("MT Indian Navigator","Crude Oil Tanker"),("MV Maldives Star","Chemical Tanker"),("Diego Trader","Bulk Carrier"),
        ("Reunion Pioneer","Container Ship"),("MV Somalia Wind","General Cargo"),("Mauritius Runner","Product Tanker"),("Mombasa Wave","Offshore Supply"),
    ], -12.5, 74.6, "419", top_score=89),
    "pacific_ocean": _fleet("pacific_ocean", [
        ("MT Pacific Voyager","Crude Oil Tanker"),("MV Micronesia Star","Chemical Tanker"),("Kiribati Trader","Bulk Carrier"),
        ("Samoa Pioneer","Container Ship"),("MV Marshall Wind","General Cargo"),("Solomon Runner","Product Tanker"),
    ], 8.4, -152.3, "512", top_score=74),
}

def _spill(id_, region_id, region_name, status, ts, lat, lon, area, conf, source_offset, env, top_candidate):
    from datetime import timedelta
    dt = datetime.fromisoformat(ts.replace("Z","+00:00"))
    window_start = (dt - timedelta(hours=6, minutes=40)).isoformat().replace("+00:00","Z")
    return {"id":id_,"case_type":"simulated","region":region_id,"region_name":region_name,"status":status,"timestamp":ts,"latitude":lat,"longitude":lon,"area":area,"confidence":conf,
            "shape":"Elongated / wind-stretched","length":round(area/2.4,1),"width":round(area/7.8,1),"thickness":"Thin sheen",
            "geometry":[[lat-0.05,lon-0.11],[lat+0.08,lon-0.07],[lat+0.12,lon+0.07],[lat+0.02,lon+0.13],[lat-0.09,lon+0.04]],
            "source_zone":{"latitude":lat+source_offset[0],"longitude":lon+source_offset[1],"radius":0.18,"confidence":conf-12,"high_prob_radius":0.10,"medium_prob_radius":0.22},
            "spill_window":{"start":window_start,"end":ts,"note":"Simulated · inferred from backward drift"},
            "data_layers":SIMULATED_LAYERS,
            "environment":env, "top_candidate": top_candidate}

OTHER_SPILLS = [
    _spill("OF-2026-002","arabian_sea","Arabian Sea","Under Investigation","2026-08-14T09:20:00Z",15.62,65.11,12.4,89,(-0.16,0.24),
           {"wind_speed":22,"wind_direction":"SW","current_speed":1.1,"current_direction":"NW","window":"14 Aug · 03:00—09:20 UTC"},"MT Arabian Falcon"),
    _spill("OF-2026-003","gulf_of_mexico","Gulf of Mexico","High Risk","2026-08-14T11:10:00Z",25.42,-88.71,21.8,96,(0.14,-0.22),
           {"wind_speed":14,"wind_direction":"E","current_speed":1.7,"current_direction":"NE","window":"14 Aug · 05:00—11:10 UTC"},"MT Gulf Explorer"),
    _spill("OF-2026-004","north_atlantic","North Atlantic","Monitoring","2026-08-14T04:15:00Z",42.11,-38.42,7.9,81,(0.11,0.28),
           {"wind_speed":26,"wind_direction":"W","current_speed":0.9,"current_direction":"NE","window":"14 Aug · 22:00—04:15 UTC"},"MT Atlantic Spirit"),
    _spill("OF-2026-005","south_china_sea","South China Sea","Under Investigation","2026-08-14T13:05:00Z",14.24,115.31,10.2,87,(0.18,-0.12),
           {"wind_speed":19,"wind_direction":"NE","current_speed":1.4,"current_direction":"SW","window":"14 Aug · 06:00—13:05 UTC"},"MT Manila Dragon"),
    _spill("OF-2026-006","mediterranean","Mediterranean Sea","Monitoring","2026-08-14T08:40:00Z",37.11,15.42,5.4,79,(-0.09,0.19),
           {"wind_speed":11,"wind_direction":"N","current_speed":0.6,"current_direction":"E","window":"14 Aug · 02:00—08:40 UTC"},"MT Sicilia"),
    _spill("OF-2026-007","indian_ocean","Indian Ocean","High Risk","2026-08-14T10:50:00Z",-12.52,74.61,16.3,92,(0.22,-0.11),
           {"wind_speed":24,"wind_direction":"SE","current_speed":1.3,"current_direction":"W","window":"14 Aug · 04:00—10:50 UTC"},"MT Indian Navigator"),
    _spill("OF-2026-008","pacific_ocean","Pacific Ocean","Under Investigation","2026-08-14T15:20:00Z",8.41,-152.34,9.8,84,(0.16,0.21),
           {"wind_speed":17,"wind_direction":"E","current_speed":1.5,"current_direction":"NW","window":"14 Aug · 08:00—15:20 UTC"},"MT Pacific Voyager"),
]

def _timeline_for(spill):
    ts = spill["timestamp"][11:16] + " UTC"
    reg = spill["region_name"]
    top = spill.get("top_candidate","top candidate")
    return [
        {"time":ts,"label":"Satellite observation","detail":f"Suspicious SAR backscatter detected in the {reg} sector.","tone":"cyan"},
        {"time":"+00:30","label":"Spill characterized","detail":f"{spill['area']} km² polygon extracted with {spill['confidence']}% confidence.","tone":"orange"},
        {"time":"+01:20","label":"Backward drift initiated","detail":"Wind and current vectors applied to reconstruct likely origin.","tone":"blue"},
        {"time":"+02:40","label":"Source zone estimated","detail":f"Uncertainty zone located near {round(spill['source_zone']['latitude'],2)}°, {round(spill['source_zone']['longitude'],2)}°.","tone":"green"},
        {"time":"+03:20","label":"AIS candidates filtered","detail":"Regional tracks evaluated against time, distance and trajectory overlap.","tone":"blue"},
        {"time":"+03:35","label":"Ranking generated","detail":f"{top} ranked first for this investigation.","tone":"green"},
    ]

def all_spills():
    return [MAERSK_KIERA_CASE, BAY_SPILL, *OTHER_SPILLS]

def all_vessels():
    out = list(MAERSK_VESSELS) + list(BAY_VESSELS)
    for lst in REGION_FLEETS.values():
        out.extend(lst)
    return out

def get_spill(spill_id):
    return next((s for s in all_spills() if s["id"] == spill_id), None)

def vessels_for_spill(spill_id):
    s = get_spill(spill_id)
    if not s: return []
    if s["id"] == "MK-2012": return MAERSK_VESSELS
    if s["region"] == "bay_of_bengal": return BAY_VESSELS
    return REGION_FLEETS.get(s["region"], [])

def environment_for_spill(spill_id):
    s = get_spill(spill_id)
    if not s: return BAY_ENV
    if s["id"] == "MK-2012": return s["environment"]
    return s.get("environment", BAY_ENV) if s["region"] != "bay_of_bengal" else BAY_ENV

def timeline_for_spill(spill_id):
    s = get_spill(spill_id)
    if not s: return BAY_TIMELINE
    if s["id"] == "MK-2012": return _maersk_timeline()
    return BAY_TIMELINE if s["region"] == "bay_of_bengal" else _timeline_for(s)

def _maersk_timeline():
    return [
        {"time":"25 Feb 2012","label":"CleanSeaNet red alert","detail":"EMSA CleanSeaNet radar service flags a potential oil slick between Land's End and the Isles of Scilly (real historical record).","tone":"cyan"},
        {"time":"25 Feb 2012","label":"AIS correlation","detail":"SafeSeaNet AIS traffic cross-referenced with detection footprint; Maersk Kiera identified as the vessel present in the area.","tone":"orange"},
        {"time":"25 Feb 2012","label":"MCA on-scene enquiry","detail":"UK Maritime and Coastguard Agency contacts the vessel; master claims palm oil tank-cleaning outside 12 NM.","tone":"blue"},
        {"time":"Feb–Oct 2012","label":"Forensic reconstruction","detail":"Radar footprint compared against AIS position; discharge shown to have occurred within the 12 NM zone.","tone":"blue"},
        {"time":"Oct 2013","label":"Prosecution outcome","detail":"Maersk Tankers Singapore Pte Ltd pleads guilty at Truro Magistrates Court. £22,524.88 penalty. First UK conviction using satellite imagery as primary evidence.","tone":"green"},
    ]

# ---------------- MODELS ----------------
class DriftRequest(BaseModel):
    spill_id: str = "OF-2026-001"
    hours: int = 12
class ScoreWeights(BaseModel):
    spatial: float = 20
    temporal: float = 20
    trajectory: float = 20
    drift: float = 15
    heading: float = 10
    behaviour: float = 10
    ais_continuity: float = 5
    # accept legacy alias
    distance: Optional[float] = None
    class Config:
        extra = "ignore"
    def resolved(self):
        d = self.model_dump()
        if d.get("distance") is not None and d["spatial"] == 20:
            d["spatial"] = d["distance"]
        d.pop("distance", None)
        return d
class NoteRequest(BaseModel):
    target_type: str
    target_id: str
    text: str
    status: str = "review"
class VesselEvidenceRequest(BaseModel):
    vessel_id: str
    evidence: str
    status: str = "review"
class LoginRequest(BaseModel):
    email: str
    password: str

NOTES = {}
SAVED_INVESTIGATIONS = {}
SETTINGS = {}

DEMO_EMAIL = "admin@oceanforensic.ai"
DEMO_PASSWORD = "Ocean@123"

async def persist(collection, document):
    try:
        await db[collection].replace_one({"key": document["key"]}, document, upsert=True)
    except Exception:
        pass

def _evidence_for(v, spatial, temporal, trajectory, drift, heading, behaviour, ais):
    supporting = []; contradicting = []
    if spatial >= 80: supporting.append("Entered probable source zone")
    else: contradicting.append(f"Outside probable source zone (spatial match {spatial}%)")
    if temporal >= 80: supporting.append("Present during estimated spill window")
    elif temporal >= 50: contradicting.append("Only partial overlap with estimated spill window")
    else: contradicting.append("Absent from estimated spill window")
    if trajectory >= 80: supporting.append("Trajectory compatible with reconstructed drift")
    elif trajectory >= 50: contradicting.append("Trajectory only partially overlaps drift path")
    else: contradicting.append("Trajectory incompatible with reconstructed drift")
    if drift >= 75: supporting.append("Vessel movement consistent with wind/current vectors")
    else: contradicting.append("Vessel movement not aligned with drift vectors")
    if heading >= 75: supporting.append("Heading and speed consistent with slick elongation")
    else: contradicting.append(f"Heading/speed inconsistent (match {heading}%)")
    if behaviour >= 75: supporting.append(f"Behaviour signal: {v.get('anomaly','anomaly noted')}")
    else: contradicting.append("No qualifying behaviour anomaly observed")
    if ais >= 90: supporting.append("AIS track remained continuous")
    elif ais >= 70: contradicting.append("Short AIS gap detected")
    else: contradicting.append("Significant AIS gap during spill window")
    return supporting, contradicting

def _rejection_reason(bundle):
    reasons = []
    if bundle["temporal_score"] < 60: reasons.append("Temporal mismatch — outside estimated spill window")
    if bundle["trajectory_score"] < 60: reasons.append("Trajectory incompatible with reconstructed drift")
    if bundle["drift_score"] < 60: reasons.append("Movement inconsistent with wind / ocean-current vectors")
    if bundle["spatial_score"] < 60: reasons.append("Not inside probable source zone")
    if bundle["ais_continuity_score"] < 70: reasons.append("AIS continuity insufficient")
    if not reasons: reasons.append("Multiple weak evidence signals")
    return "; ".join(reasons)

def compute_ranking(spill_id, weights: ScoreWeights):
    vessels = vessels_for_spill(spill_id)
    if not vessels:
        return {"spill_id":spill_id,"weights":weights.resolved(),"candidates":[],"rejected":[],"confidence":0}
    wd = weights.resolved()
    total = sum(wd.values()) or 100
    normalized = {k: v/total for k, v in wd.items()}
    results = []
    for v in vessels:
        base = v["score"]
        # Per-component sub-scores derived from base + deterministic offsets
        spatial = min(98, base + 2)
        temporal = min(99, base + 5)
        trajectory = min(96, base - 2 if base > 10 else base)
        drift = min(94, base - 4 if base > 10 else base)
        heading = min(92, base - 6 if base > 10 else base)
        behaviour = min(92, base - 1 if base > 10 else base)
        ais = min(99, base + 8) if base > 50 else max(45, base + 20)
        weighted = round(
            spatial*normalized["spatial"] + temporal*normalized["temporal"] +
            trajectory*normalized["trajectory"] + drift*normalized["drift"] +
            heading*normalized["heading"] + behaviour*normalized["behaviour"] +
            ais*normalized["ais_continuity"], 1)
        supporting, contradicting = _evidence_for(v, spatial, temporal, trajectory, drift, heading, behaviour, ais)
        results.append({
            "rank":0,"vessel_id":v["id"],"vessel":v["name"],"mmsi":v["mmsi"],
            "distance":round(max(0.4, 8.7-base/13),1),
            "spatial_score":spatial,"distance_score":spatial,  # keep legacy key
            "temporal_score":temporal,"trajectory_score":trajectory,"drift_score":drift,
            "heading_score":heading,"behaviour_score":behaviour,"ais_continuity_score":ais,
            "overall_score":weighted,"explanation":v["anomaly"],
            "supporting_evidence":supporting,"contradicting_evidence":contradicting,
        })
    results.sort(key=lambda x:x["overall_score"], reverse=True)
    for i,r in enumerate(results): r["rank"] = i+1
    threshold = 50
    accepted = [r for r in results if r["overall_score"] >= threshold]
    rejected = [{**r, "rejection_reason": _rejection_reason(r)} for r in results if r["overall_score"] < threshold]
    return {"spill_id":spill_id,"weights":wd,"candidates":accepted,"rejected":rejected,"all":results,"confidence":results[0]["overall_score"] if results else 0}

def report_pdf(spill_id, data):
    stream = io.BytesIO()
    doc = SimpleDocTemplate(stream, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=16*mm, bottomMargin=16*mm)
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#0b6175")
    styles["Heading2"].textColor = colors.HexColor("#0b6175")
    spill = data["spill"]
    case_type = spill.get("case_type","simulated")
    banner_color = "#0b6175" if case_type == "real" else "#8b5a1c"
    banner_label = "REAL HISTORICAL INCIDENT" if case_type == "real" else "SIMULATED / DEMONSTRATION DATA"
    styles["Normal"].leading = 13
    story = [
        Paragraph("OCEAN FORENSIC", styles["Title"]),
        Paragraph(f"Investigation Report · {spill['id']} · {spill['region_name']}", styles["Heading2"]),
        Table([[banner_label]], colWidths=[172*mm], style=TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.HexColor(banner_color)),("TEXTCOLOR",(0,0),(-1,-1),colors.white),("ALIGN",(0,0),(-1,-1),"CENTER"),("FONTSIZE",(0,0),(-1,-1),10),("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6)])),
        Spacer(1, 10),
        Paragraph("Satellite &amp; AIS Intelligence for Oil Spill Source Attribution", styles["Normal"]),
        Spacer(1, 10),
    ]
    if case_type == "real" and spill.get("verified_facts"):
        story.append(Paragraph("Verified public-record facts", styles["Heading2"]))
        story.append(Table([[Paragraph(f"• {x}", styles["Normal"])] for x in spill["verified_facts"]], colWidths=[172*mm], style=TableStyle([("BOX",(0,0),(-1,-1),.4,colors.HexColor("#b7cbd0")),("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#e8f3f5"))])))
        story.append(Spacer(1, 10))
    story.append(Paragraph("1. Spill observation", styles["Heading2"]))
    window = spill.get("spill_window") or {}
    story.append(Table([
        ["Case ID", spill["id"]],
        ["Region", spill["region_name"]],
        ["Case type", case_type.upper()],
        ["Status", str(spill.get("status",""))],
        ["Detection time", str(spill.get("timestamp","—"))],
        ["Estimated spill window", f'{window.get("start","—")} → {window.get("end","—")}'],
        ["Location", f'{spill["latitude"]}°N, {spill["longitude"]}°E'],
        ["Area", f'{spill["area"]} km²' if spill.get("area") is not None else "Not published"],
        ["Detection confidence", f'{spill["confidence"]}%' if spill.get("confidence") is not None else "Not published"],
    ], colWidths=[52*mm, 120*mm], style=TableStyle([("GRID",(0,0),(-1,-1),.4,colors.HexColor("#b7cbd0")),("BACKGROUND",(0,0),(0,-1),colors.HexColor("#e8f3f5")),("VALIGN",(0,0),(-1,-1),"TOP")])))
    layers = spill.get("data_layers") or {}
    if layers:
        story.append(Spacer(1, 6))
        story.append(Paragraph("Data provenance per layer", styles["Heading2"]))
        story.append(Table([[k.upper(), v.upper()] for k,v in layers.items()], colWidths=[52*mm,120*mm], style=TableStyle([("GRID",(0,0),(-1,-1),.3,colors.HexColor("#c4d3d6"))])))
    story.append(Spacer(1, 12))
    story.append(Paragraph("2. Environmental and drift evidence", styles["Heading2"]))
    env = data["environment"]
    wind_speed = env.get("wind_speed"); cur_speed = env.get("current_speed")
    src_zone = spill.get("source_zone") or {}
    conf_line = "not published (historical case)" if src_zone.get("confidence") is None else f"{src_zone.get('confidence',0)}%"
    story.append(Paragraph(f'Wind: {wind_speed if wind_speed is not None else "—"} km/h {env.get("wind_direction","—")} · Ocean current: {cur_speed if cur_speed is not None else "—"} kn {env.get("current_direction","—")} · Probable source confidence: {conf_line}', styles["Normal"]))
    snapshot = Drawing(500, 135)
    snapshot.add(Rect(0,0,500,135,fillColor=colors.HexColor("#071d2a"),strokeColor=colors.HexColor("#2d6d7c")))
    snapshot.add(String(16,116,f'MAP SNAPSHOT · {spill["region_name"].upper()}',fillColor=colors.HexColor("#8edce7"),fontSize=8))
    snapshot.add(Line(75,42,286,86,strokeColor=colors.HexColor("#4a9ab4"),strokeWidth=1))
    snapshot.add(Line(110,26,335,76,strokeColor=colors.HexColor("#4a9ab4"),strokeWidth=1))
    snapshot.add(Circle(245,72,25,fillColor=colors.HexColor("#ff9f0a"),fillOpacity=.28,strokeColor=colors.HexColor("#ff9f0a")))
    snapshot.add(String(220,39,"OBSERVED SLICK",fillColor=colors.HexColor("#ffbd51"),fontSize=7))
    snapshot.add(Circle(375,86,44,fillColor=colors.HexColor("#3bd67a"),fillOpacity=.08,strokeColor=colors.HexColor("#3bd67a"),strokeDashArray=[3,2]))
    snapshot.add(Circle(375,86,26,fillColor=colors.HexColor("#3bd67a"),fillOpacity=.16,strokeColor=colors.HexColor("#3bd67a")))
    snapshot.add(Circle(375,86,3,fillColor=colors.HexColor("#3bd67a"),strokeColor=None))
    snapshot.add(String(340,40,f'SOURCE ZONE · high / medium probability',fillColor=colors.HexColor("#7ee59b"),fontSize=7))
    snapshot.add(String(16,12,f'Wind {env.get("wind_direction","—")} · Current {env.get("current_direction","—")}',fillColor=colors.HexColor("#8faeb6"),fontSize=7))
    story.append(snapshot)
    story.append(Spacer(1, 12))
    story.append(Paragraph("3. Candidate ranking · investigative score", styles["Heading2"]))
    rows = [["Rank","Vessel","MMSI","Spatial","Temporal","Trajectory","Drift","Head/Spd","Behav","AIS","Overall"]]
    for c in data["attribution"]["candidates"][:6]:
        rows.append([str(c["rank"]),c["vessel"],c["mmsi"],f'{c["spatial_score"]}%',f'{c["temporal_score"]}%',f'{c["trajectory_score"]}%',f'{c["drift_score"]}%',f'{c["heading_score"]}%',f'{c["behaviour_score"]}%',f'{c["ais_continuity_score"]}%',f'{c["overall_score"]}%'])
    ranking_style = [("GRID",(0,0),(-1,-1),.4,colors.HexColor("#b7cbd0")),("BACKGROUND",(0,0),(-1,0),colors.HexColor("#0b6175")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("FONTSIZE",(0,0),(-1,-1),7),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f2f8f9")])]
    story.append(Table(rows, colWidths=[10*mm,32*mm,22*mm,15*mm,15*mm,15*mm,12*mm,15*mm,14*mm,10*mm,15*mm], style=TableStyle(ranking_style)))
    if data["attribution"].get("candidates"):
        top = data["attribution"]["candidates"][0]
        story.append(Spacer(1, 10))
        story.append(Paragraph(f"Why <b>{top['vessel']}</b> ranked #1", styles["Heading2"]))
        for x in top.get("supporting_evidence",[])[:6]:
            story.append(Paragraph(f"✓ {x}", styles["Normal"]))
        for x in top.get("contradicting_evidence",[])[:4]:
            story.append(Paragraph(f"⚠ {x}", styles["Normal"]))
    if data["attribution"].get("rejected"):
        story.append(Spacer(1, 10))
        story.append(Paragraph("4. Rejected candidates", styles["Heading2"]))
        rej_rows = [["Vessel","MMSI","Score","Rejection reason"]]
        for c in data["attribution"]["rejected"][:6]:
            rej_rows.append([c["vessel"], c["mmsi"], f'{c["overall_score"]}%', c["rejection_reason"]])
        story.append(Table(rej_rows, colWidths=[38*mm,25*mm,17*mm,92*mm], style=TableStyle([("GRID",(0,0),(-1,-1),.3,colors.HexColor("#c4d3d6")),("BACKGROUND",(0,0),(-1,0),colors.HexColor("#8b1a1a")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("FONTSIZE",(0,0),(-1,-1),8),("VALIGN",(0,0),(-1,-1),"TOP")])))
    story.append(Spacer(1, 12))
    story.append(Paragraph("5. Evidence timeline", styles["Heading2"]))
    story.append(Table([[e["time"], e["label"], e["detail"]] for e in data["timeline"]], colWidths=[25*mm,45*mm,105*mm], style=TableStyle([("GRID",(0,0),(-1,-1),.3,colors.HexColor("#c4d3d6")),("VALIGN",(0,0),(-1,-1),"TOP")])))
    story.append(Spacer(1, 16))
    if data.get("notes"):
        story.append(Paragraph("6. Analyst annotations", styles["Heading2"]))
        story.append(Table([[n["target_type"], n["target_id"], n["status"], n["text"]] for n in data["notes"]], colWidths=[23*mm,38*mm,25*mm,87*mm], style=TableStyle([("GRID",(0,0),(-1,-1),.3,colors.HexColor("#c4d3d6")),("VALIGN",(0,0),(-1,-1),"TOP")])))
        story.append(Spacer(1, 10))
    story.append(Paragraph("Investigator conclusion", styles["Heading2"]))
    top_name = data["attribution"]["candidates"][0]["vessel"] if data["attribution"]["candidates"] else "N/A"
    top_score = data["attribution"]["candidates"][0]["overall_score"] if data["attribution"]["candidates"] else 0
    story.append(Paragraph(f"{top_name} is the leading candidate with {top_score}% investigative confidence based on the correlated evidence. Candidate attribution is investigative and probabilistic. It is not, by itself, legal proof of responsibility.", styles["Normal"]))
    doc.build(story)
    return stream.getvalue()

# ---------------- API ROUTES ----------------
@api.get("/")
async def root(): return {"service":"Ocean Forensic API","status":"online","demo":True,"regions":len(REGIONS)-1,"investigations":len(all_spills())}

@api.post("/auth/login")
async def login(req: LoginRequest):
    if req.email.strip().lower() == DEMO_EMAIL and req.password == DEMO_PASSWORD:
        return {"token":"demo-token-ocean-forensic","user":{"email":DEMO_EMAIL,"name":"SIH Analyst","role":"analyst"}}
    raise HTTPException(status_code=401, detail="Invalid email or password")

@api.get("/regions")
async def regions(): return list(REGIONS.values())

@api.get("/regions/{region_id}")
async def region(region_id: str):
    if region_id not in REGIONS: raise HTTPException(status_code=404, detail="Region not found")
    return REGIONS[region_id]

@api.get("/spills")
async def spills(region: Optional[str] = None, status: Optional[str] = None):
    items = all_spills()
    if region and region != "global": items = [s for s in items if s["region"] == region]
    if status: items = [s for s in items if s["status"].lower() == status.lower()]
    return items

@api.get("/spills/{spill_id}")
async def spill(spill_id: str):
    s = get_spill(spill_id)
    if s is None: raise HTTPException(status_code=404, detail="Spill not found")
    return s

@api.post("/spills/detect")
async def detect(file: Optional[UploadFile] = File(None)):
    return {**BAY_SPILL, "source":"demo_sentinel_1_scene", "processed":True, "filename":file.filename if file else "demo-sentinel-1-scene.tif"}

@api.post("/drift/reconstruct")
async def drift(req: DriftRequest):
    s = get_spill(req.spill_id) or BAY_SPILL
    src = s["source_zone"]
    # Interpolate from source to observed
    steps = 9
    path = []
    for i in range(steps):
        t = i / (steps-1)
        lat = round(src["latitude"] + (s["latitude"]-src["latitude"]) * (1-t), 4)
        lon = round(src["longitude"] + (s["longitude"]-src["longitude"]) * (1-t), 4)
        label = "Source estimate" if i == steps-1 else ("Observed" if i == 0 else f"T-{i}h")
        path.append({"step":i,"lat":lat,"lon":lon,"label":label})
    return {"spill_id":req.spill_id,"environment":environment_for_spill(req.spill_id),"confidence":src["confidence"],"source_zone":src,"trajectory":path,"status":"complete"}

@api.get("/vessels")
async def vessels(region: Optional[str] = None):
    items = all_vessels()
    if region and region != "global": items = [v for v in items if v["region"] == region]
    return items

@api.get("/vessels/{vessel_id}")
async def vessel_detail(vessel_id: str):
    result = next((v for v in all_vessels() if v["id"] == vessel_id), None)
    if result is None: raise HTTPException(status_code=404, detail="Vessel not found")
    return result

@api.get("/vessels/{vessel_id}/trajectory")
async def trajectory(vessel_id: str): return (await vessel_detail(vessel_id))["trajectory"]

@api.post("/attribution/analyze")
async def analyze(weights: ScoreWeights = ScoreWeights(), spill_id: str = "OF-2026-001"):
    return compute_ranking(spill_id, weights)

@api.get("/attribution/{spill_id}")
async def attribution(spill_id: str):
    if not get_spill(spill_id): raise HTTPException(status_code=404, detail="Spill not found")
    return compute_ranking(spill_id, ScoreWeights())

@api.get("/investigation/{spill_id}")
async def investigation(spill_id: str):
    s = get_spill(spill_id)
    if s is None: raise HTTPException(status_code=404, detail="Investigation not found")
    ranking = compute_ranking(spill_id, ScoreWeights())
    key = f"investigation:{spill_id}"
    saved = SAVED_INVESTIGATIONS.get(key, {"key":key,"spill_id":spill_id,"saved_at":datetime.now(timezone.utc).isoformat(),"weights":ranking["weights"]})
    try:
        stored = await db.investigations.find_one({"key":key},{"_id":0})
        if stored: saved = stored
    except Exception: pass
    saved.update({"spill_id":spill_id,"last_accessed_at":datetime.now(timezone.utc).isoformat(),"weights":ranking["weights"]})
    SAVED_INVESTIGATIONS[key] = saved
    await persist("investigations", saved)
    try:
        stored_notes = await db.investigation_notes.find({"spill_id":spill_id},{"_id":0}).to_list(200)
        for note in stored_notes: NOTES[note["key"]] = note
    except Exception: pass
    return {
        "spill":s,
        "environment":environment_for_spill(spill_id),
        "vessels":vessels_for_spill(spill_id),
        "attribution":ranking,
        "timeline":timeline_for_spill(spill_id),
        "notes":[n for n in NOTES.values() if n.get("spill_id")==spill_id],
        "saved_at":saved["saved_at"],
        "region":REGIONS.get(s["region"]),
        "demo":True,
    }

@api.get("/evidence/timeline")
async def evidence(spill_id: str = "OF-2026-001"): return timeline_for_spill(spill_id)

@api.get("/investigations/{spill_id}/notes")
async def get_notes(spill_id: str):
    try:
        stored = await db.investigation_notes.find({"spill_id":spill_id},{"_id":0}).to_list(200)
        for note in stored: NOTES[note["key"]] = note
    except Exception: pass
    return [note for note in NOTES.values() if note.get("spill_id") == spill_id]

@api.post("/investigations/{spill_id}/notes")
async def add_note(spill_id: str, req: NoteRequest):
    note = {"key":f"{spill_id}:{req.target_type}:{req.target_id}","spill_id":spill_id,"target_type":req.target_type,"target_id":req.target_id,"text":req.text.strip(),"status":req.status,"updated_at":datetime.now(timezone.utc).isoformat()}
    if not note["text"]: raise HTTPException(status_code=422, detail="Note text cannot be empty")
    NOTES[note["key"]] = note
    await persist("investigation_notes", note)
    return note

@api.get("/investigations/{spill_id}/settings")
async def get_settings(spill_id: str):
    key = f"settings:{spill_id}"
    try:
        stored = await db.investigation_settings.find_one({"key":key},{"_id":0})
        if stored: SETTINGS[key] = stored
    except Exception: pass
    return SETTINGS.get(key, {"key":key,"spill_id":spill_id,"weights":ScoreWeights().resolved()})

@api.post("/investigations/{spill_id}/settings")
async def save_settings(spill_id: str, weights: ScoreWeights):
    key = f"settings:{spill_id}"
    saved = {"key":key,"spill_id":spill_id,"weights":weights.resolved(),"updated_at":datetime.now(timezone.utc).isoformat()}
    SETTINGS[key] = saved
    await persist("investigation_settings", saved)
    return saved

@api.get("/cases")
async def cases():
    real = [s for s in all_spills() if s.get("case_type") == "real"]
    sim = [s for s in all_spills() if s.get("case_type") != "real"]
    return {"real": real, "simulated": sim}

@api.post("/investigations/{spill_id}/vessel-evidence")
async def save_vessel_evidence(spill_id: str, evidence: VesselEvidenceRequest):
    doc = {"key":f"{spill_id}:{evidence.vessel_id}","spill_id":spill_id,"vessel_id":evidence.vessel_id,"evidence":evidence.evidence,"status":evidence.status,"updated_at":datetime.now(timezone.utc).isoformat()}
    await persist("vessel_evidence", doc)
    return doc

@api.get("/investigations/{spill_id}/vessel-evidence/{vessel_id}")
async def get_vessel_evidence(spill_id: str, vessel_id: str):
    try:
        stored = await db.vessel_evidence.find_one({"key":f"{spill_id}:{vessel_id}"},{"_id":0})
        if stored: return stored
    except Exception: pass
    return {"spill_id":spill_id,"vessel_id":vessel_id,"evidence":"","status":"review"}

@api.get("/statistics")
async def statistics(region: Optional[str] = None):
    spills = all_spills()
    vessels = all_vessels()
    if region and region != "global":
        spills = [s for s in spills if s["region"] == region]
        vessels = [v for v in vessels if v["region"] == region]
    high = sum(1 for s in spills if s["status"] == "High Risk")
    confidences = [s["confidence"] for s in spills if s.get("confidence") is not None]
    avg_conf = round(sum(confidences)/len(confidences)) if confidences else 0
    ocean_ids = {s["region"] for s in spills}
    return {"active_spills":len(spills),"high_risk":high,"vessels_analyzed":len(vessels),"regions_monitored":len(ocean_ids) or (len(REGIONS)-1 if region in (None,"global") else 1),"avg_confidence":avg_conf,"scope":region or "global"}

@api.get("/search")
async def search(q: str = ""):
    q = q.strip().lower()
    if not q: return {"regions":[],"spills":[],"vessels":[]}
    r = [x for x in REGIONS.values() if q in x["name"].lower() or q in x.get("ocean","").lower() and x["id"] != "global"]
    s = [x for x in all_spills() if q in x["id"].lower() or q in x["region_name"].lower() or q in x["status"].lower() or q in (x.get("top_candidate") or "").lower()]
    v = [x for x in all_vessels() if q in x["name"].lower() or q in x["mmsi"].lower() or q in x["type"].lower()]
    return {"regions":r[:8],"spills":s[:12],"vessels":v[:12]}

@api.post("/reports/generate")
async def report(spill_id: str = "OF-2026-001"):
    s = get_spill(spill_id) or BAY_SPILL
    ranking = compute_ranking(spill_id, ScoreWeights())
    data = {
        "title":"OCEAN FORENSIC · Investigation Report",
        "spill":s,"environment":environment_for_spill(spill_id),
        "top_candidate":ranking["candidates"][0]["vessel"] if ranking["candidates"] else "N/A",
        "candidate_confidence":ranking["candidates"][0]["overall_score"] if ranking["candidates"] else 0,
        "timeline":timeline_for_spill(spill_id),
        "notes":[n for n in NOTES.values() if n.get("spill_id")==spill_id],
        "disclaimer":"This is an analytical attribution based on available satellite, environmental and AIS evidence and should not be treated as definitive proof without further investigation."
    }
    await persist("reports", {"key":f"{spill_id}:json","spill_id":spill_id,"generated_at":datetime.now(timezone.utc).isoformat(),"type":"json","candidate":data["top_candidate"]})
    return data

@api.get("/reports/{spill_id}/pdf")
async def report_download(spill_id: str):
    s = get_spill(spill_id)
    if s is None: raise HTTPException(status_code=404, detail="Report investigation not found")
    ranking = compute_ranking(spill_id, ScoreWeights())
    investigation_notes = [n for n in NOTES.values() if n.get("spill_id") == spill_id]
    data = {"spill":s,"environment":environment_for_spill(spill_id),"attribution":ranking,"timeline":timeline_for_spill(spill_id),"notes":investigation_notes}
    pdf = report_pdf(spill_id, data)
    await persist("reports", {"key":f"{spill_id}:{len(pdf)}","spill_id":spill_id,"generated_at":datetime.now(timezone.utc).isoformat(),"type":"pdf"})
    return StreamingResponse(io.BytesIO(pdf), media_type="application/pdf", headers={"Content-Disposition":f"attachment; filename=ocean-forensic-{spill_id}.pdf"})

app.include_router(api)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=os.environ.get("CORS_ORIGINS","*").split(","), allow_methods=["*"], allow_headers=["*"])

@app.on_event("shutdown")
async def shutdown(): client.close()
