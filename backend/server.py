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

BAY_SPILL = {"id":"OF-2026-001","region":"bay_of_bengal","region_name":"Bay of Bengal","status":"High Risk","timestamp":"2026-08-14T06:40:00Z","latitude":13.0827,"longitude":80.2707,"area":18.6,"confidence":94,"shape":"Elongated / wind-stretched","length":7.8,"width":2.4,"thickness":"Thin sheen","geometry":[[13.03,80.16],[13.16,80.20],[13.20,80.34],[13.10,80.40],[12.99,80.31]],"source_zone":{"latitude":12.91,"longitude":80.62,"radius":0.18,"confidence":82}}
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
    return {"id":id_,"region":region_id,"region_name":region_name,"status":status,"timestamp":ts,"latitude":lat,"longitude":lon,"area":area,"confidence":conf,
            "shape":"Elongated / wind-stretched","length":round(area/2.4,1),"width":round(area/7.8,1),"thickness":"Thin sheen",
            "geometry":[[lat-0.05,lon-0.11],[lat+0.08,lon-0.07],[lat+0.12,lon+0.07],[lat+0.02,lon+0.13],[lat-0.09,lon+0.04]],
            "source_zone":{"latitude":lat+source_offset[0],"longitude":lon+source_offset[1],"radius":0.18,"confidence":conf-12},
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
    return [BAY_SPILL, *OTHER_SPILLS]

def all_vessels():
    out = list(BAY_VESSELS)
    for lst in REGION_FLEETS.values():
        out.extend(lst)
    return out

def get_spill(spill_id):
    return next((s for s in all_spills() if s["id"] == spill_id), None)

def vessels_for_spill(spill_id):
    s = get_spill(spill_id)
    if not s: return []
    if s["region"] == "bay_of_bengal": return BAY_VESSELS
    return REGION_FLEETS.get(s["region"], [])

def environment_for_spill(spill_id):
    s = get_spill(spill_id)
    if not s: return BAY_ENV
    return s.get("environment", BAY_ENV) if s["region"] != "bay_of_bengal" else BAY_ENV

def timeline_for_spill(spill_id):
    s = get_spill(spill_id)
    if not s: return BAY_TIMELINE
    return BAY_TIMELINE if s["region"] == "bay_of_bengal" else _timeline_for(s)

# ---------------- MODELS ----------------
class DriftRequest(BaseModel):
    spill_id: str = "OF-2026-001"
    hours: int = 12
class ScoreWeights(BaseModel):
    distance: float = 20
    temporal: float = 20
    trajectory: float = 20
    drift: float = 15
    heading: float = 10
    behaviour: float = 15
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

def compute_ranking(spill_id, weights: ScoreWeights):
    vessels = vessels_for_spill(spill_id)
    if not vessels:
        return {"spill_id":spill_id,"weights":weights.model_dump(),"candidates":[],"confidence":0}
    total = sum(weights.model_dump().values()) or 100
    results = []
    for v in vessels:
        base = v["score"]
        score = round(base * (total/100), 1)
        results.append({
            "rank":0,"vessel_id":v["id"],"vessel":v["name"],"mmsi":v["mmsi"],
            "distance":round(max(0.4, 8.7-base/13),1),
            "distance_score":min(98,base+2),"temporal_score":min(99,base+5),
            "trajectory_score":min(96,base-2 if base>10 else base),
            "drift_score":min(94,base-4 if base>10 else base),
            "behaviour_score":min(92,base-1 if base>10 else base),
            "overall_score":score,"explanation":v["anomaly"],
        })
    results.sort(key=lambda x:x["overall_score"], reverse=True)
    for i,r in enumerate(results): r["rank"] = i+1
    return {"spill_id":spill_id,"weights":weights.model_dump(),"candidates":results,"confidence":results[0]["overall_score"] if results else 0}

def report_pdf(spill_id, data):
    stream = io.BytesIO()
    doc = SimpleDocTemplate(stream, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=16*mm, bottomMargin=16*mm)
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#0b6175")
    styles["Heading2"].textColor = colors.HexColor("#0b6175")
    spill = data["spill"]
    story = [
        Paragraph("OCEAN FORENSIC", styles["Title"]),
        Paragraph(f"Investigation Report · {spill['id']} · {spill['region_name']}", styles["Heading2"]),
        Spacer(1, 8),
        Paragraph("Satellite & AIS Intelligence for Oil Spill Source Attribution — Demo / Simulated Data", styles["Normal"]),
        Spacer(1, 12),
        Paragraph("1. Spill observation", styles["Heading2"]),
        Table([
            ["Spill ID", spill["id"]],
            ["Region", spill["region_name"]],
            ["Status", spill.get("status","")],
            ["Detected", spill["timestamp"]],
            ["Location", f'{spill["latitude"]}°N, {spill["longitude"]}°E'],
            ["Area", f'{spill["area"]} km²'],
            ["Detection confidence", f'{spill["confidence"]}%'],
        ], colWidths=[52*mm, 105*mm], style=TableStyle([("GRID",(0,0),(-1,-1),.4,colors.HexColor("#b7cbd0")),("BACKGROUND",(0,0),(0,-1),colors.HexColor("#e8f3f5")),("VALIGN",(0,0),(-1,-1),"TOP")])),
        Spacer(1, 12),
        Paragraph("2. Environmental and drift evidence", styles["Heading2"]),
    ]
    env = data["environment"]
    story.append(Paragraph(f'Wind: {env["wind_speed"]} km/h {env["wind_direction"]} · Ocean current: {env["current_speed"]} knots {env["current_direction"]} · Probable source confidence: {spill["source_zone"]["confidence"]}%', styles["Normal"]))
    snapshot = Drawing(500, 135)
    snapshot.add(Rect(0,0,500,135,fillColor=colors.HexColor("#071d2a"),strokeColor=colors.HexColor("#2d6d7c")))
    snapshot.add(String(16,116,f'MAP SNAPSHOT · {spill["region_name"].upper()} / DEMO SCENE',fillColor=colors.HexColor("#8edce7"),fontSize=8))
    snapshot.add(Line(75,42,286,86,strokeColor=colors.HexColor("#4a9ab4"),strokeWidth=1))
    snapshot.add(Line(110,26,335,76,strokeColor=colors.HexColor("#4a9ab4"),strokeWidth=1))
    snapshot.add(Circle(245,72,25,fillColor=colors.HexColor("#ff9f0a"),fillOpacity=.28,strokeColor=colors.HexColor("#ff9f0a")))
    snapshot.add(String(220,39,"OBSERVED SLICK",fillColor=colors.HexColor("#ffbd51"),fontSize=7))
    snapshot.add(Circle(375,86,34,fillColor=colors.HexColor("#3bd67a"),fillOpacity=.12,strokeColor=colors.HexColor("#3bd67a")))
    snapshot.add(Circle(375,86,3,fillColor=colors.HexColor("#3bd67a"),strokeColor=None))
    snapshot.add(String(348,40,f'SOURCE ZONE · {spill["source_zone"]["confidence"]}%',fillColor=colors.HexColor("#7ee59b"),fontSize=7))
    snapshot.add(String(16,12,f'Wind {env["wind_direction"]} {env["wind_speed"]} km/h  ·  Current {env["current_direction"]} {env["current_speed"]} kt',fillColor=colors.HexColor("#8faeb6"),fontSize=7))
    story.append(snapshot)
    story.append(Spacer(1, 12))
    story.append(Paragraph("3. Candidate ranking", styles["Heading2"]))
    rows = [["Rank","Vessel","MMSI","Distance","Overall"]]
    for c in data["attribution"]["candidates"][:5]:
        rows.append([str(c["rank"]),c["vessel"],c["mmsi"],f'{c["distance"]} NM',f'{c["overall_score"]}%'])
    ranking_style = [("GRID",(0,0),(-1,-1),.4,colors.HexColor("#b7cbd0")),("BACKGROUND",(0,0),(-1,0),colors.HexColor("#0b6175")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f2f8f9")])]
    story.append(Table(rows, colWidths=[14*mm,48*mm,38*mm,30*mm,25*mm], style=TableStyle(ranking_style)))
    story.append(Spacer(1, 12))
    story.append(Paragraph("4. Evidence timeline", styles["Heading2"]))
    story.append(Table([[e["time"], e["label"], e["detail"]] for e in data["timeline"]], colWidths=[25*mm,45*mm,105*mm], style=TableStyle([("GRID",(0,0),(-1,-1),.3,colors.HexColor("#c4d3d6")),("VALIGN",(0,0),(-1,-1),"TOP")])))
    story.append(Spacer(1, 16))
    if data.get("notes"):
        story.append(Paragraph("5. Analyst annotations", styles["Heading2"]))
        story.append(Table([[n["target_type"], n["target_id"], n["status"], n["text"]] for n in data["notes"]], colWidths=[23*mm,38*mm,25*mm,87*mm], style=TableStyle([("GRID",(0,0),(-1,-1),.3,colors.HexColor("#c4d3d6")),("VALIGN",(0,0),(-1,-1),"TOP")])))
        story.append(Spacer(1, 10))
    story.append(Paragraph("Investigation conclusion", styles["Heading2"]))
    top_name = data["attribution"]["candidates"][0]["vessel"] if data["attribution"]["candidates"] else "N/A"
    top_score = data["attribution"]["candidates"][0]["overall_score"] if data["attribution"]["candidates"] else 0
    story.append(Paragraph(f"{top_name} is ranked #1 with {top_score}% candidate confidence based on the available evidence. This is an analytical attribution based on available satellite, environmental and AIS evidence and should not be treated as definitive proof without further investigation.", styles["Normal"]))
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
    return SETTINGS.get(key, {"key":key,"spill_id":spill_id,"weights":ScoreWeights().model_dump()})

@api.post("/investigations/{spill_id}/settings")
async def save_settings(spill_id: str, weights: ScoreWeights):
    key = f"settings:{spill_id}"
    saved = {"key":key,"spill_id":spill_id,"weights":weights.model_dump(),"updated_at":datetime.now(timezone.utc).isoformat()}
    SETTINGS[key] = saved
    await persist("investigation_settings", saved)
    return saved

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
    confidences = [s["confidence"] for s in spills]
    avg_conf = round(sum(confidences)/len(confidences)) if confidences else 0
    ocean_ids = {s["region"] for s in spills}
    return {"active_spills":len(spills),"high_risk":high,"vessels_analyzed":len(vessels),"regions_monitored":len(ocean_ids) or (len(REGIONS)-1 if region in (None,"global") else 1),"avg_confidence":avg_conf,"scope":region or "global"}

@api.get("/search")
async def search(q: str = ""):
    q = q.strip().lower()
    if not q: return {"regions":[],"spills":[],"vessels":[]}
    r = [x for x in REGIONS.values() if q in x["name"].lower() or q in x.get("ocean","").lower() and x["id"] != "global"]
    s = [x for x in all_spills() if q in x["id"].lower() or q in x["region_name"].lower() or q in x["status"].lower()]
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
