from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional
import os, io, json, math
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.graphics.shapes import Drawing, Rect, Circle, String, Line

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")
mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url, serverSelectionTimeoutMS=800)
db = client[os.environ["DB_NAME"]]
app = FastAPI(title="Ocean Forensic API")
api = APIRouter(prefix="/api")

def vessel(name, mmsi, imo, kind, lat, lon, speed, heading, score, anomaly, color):
    points = [{"lat": round(lat + i * 0.12, 3), "lon": round(lon + i * 0.18, 3), "time": f"{6+i:02d}:00"} for i in range(-4, 5)]
    return {"id": mmsi, "name": name, "mmsi": mmsi, "imo": imo, "type": kind, "latitude": lat, "longitude": lon, "speed": speed, "heading": heading, "destination": "Singapore Anchorage", "last_update": "2026-08-14T09:45:00Z", "score": score, "anomaly": anomaly, "color": color, "trajectory": points}

VESSELS = [
    vessel("MT Ocean Star", "636019842", "9382014", "Crude Oil Tanker", 12.91, 80.62, 9.8, 247, 91, "Course deviation of 27° · 2.4h before origin", "#ff5b4d"),
    vessel("MV Blue Horizon", "563881200", "9711021", "Chemical Tanker", 13.34, 80.91, 11.2, 262, 78, "Short AIS gap · 18 min", "#ff9f0a"),
    vessel("Sea Falcon", "477114300", "9523018", "Bulk Carrier", 12.58, 80.24, 13.4, 228, 61, "No anomaly detected", "#f0b429"),
    vessel("Eastern Trader", "352003901", "9251880", "Container Ship", 13.66, 80.48, 16.1, 276, 43, "Minor route deviation", "#7a8ca5"),
    vessel("MV Coral Wind", "563092100", "9801128", "General Cargo", 12.23, 80.85, 8.4, 190, 37, "No anomaly detected", "#7a8ca5"),
    vessel("Chennai Express", "419001122", "9443910", "Container Ship", 13.88, 80.18, 14.7, 315, 29, "No anomaly detected", "#7a8ca5"),
    vessel("Arctic Meridian", "636021331", "9617734", "LNG Carrier", 12.02, 80.12, 12.2, 201, 24, "No anomaly detected", "#7a8ca5"),
    vessel("Sagar Kiran", "419009876", "9172004", "Product Tanker", 14.08, 81.02, 10.1, 286, 19, "No anomaly detected", "#7a8ca5"),
    vessel("Pacific Weaver", "525100882", "9350191", "Bulk Carrier", 11.72, 80.94, 15.8, 164, 12, "No anomaly detected", "#7a8ca5"),
    vessel("Nila Star", "419221001", "9892214", "Offshore Supply", 13.15, 79.74, 7.2, 42, 8, "No anomaly detected", "#7a8ca5"),
]

SPILL = {"id":"OF-2026-001", "timestamp":"2026-08-14T06:40:00Z", "latitude":13.0827, "longitude":80.2707, "area":18.6, "confidence":94, "shape":"Elongated / wind-stretched", "length":7.8, "width":2.4, "thickness":"Thin sheen", "geometry":[[13.03,80.16],[13.16,80.20],[13.20,80.34],[13.10,80.40],[12.99,80.31]], "source_zone":{"latitude":12.91,"longitude":80.62,"radius":0.18,"confidence":82}}
ENV = {"wind_speed":18,"wind_direction":"NE","current_speed":1.2,"current_direction":"E","window":"14 Aug · 00:00—06:40 UTC"}
TIMELINE = [{"time":"06:40 UTC","label":"Satellite observation","detail":"Suspicious SAR backscatter detected in the Chennai offshore sector.","tone":"cyan"},{"time":"07:10 UTC","label":"Spill characterized","detail":"18.6 km² elongated thin-sheen polygon extracted with 94% confidence.","tone":"orange"},{"time":"08:00 UTC","label":"Backward drift initiated","detail":"Wind and current vectors applied to reconstruct likely origin.","tone":"blue"},{"time":"09:20 UTC","label":"Source zone estimated","detail":"0.18° uncertainty zone located east of the observed slick.","tone":"green"},{"time":"10:00 UTC","label":"AIS candidates filtered","detail":"10 tracks evaluated against time, distance and trajectory overlap.","tone":"blue"},{"time":"10:15 UTC","label":"Ranking generated","detail":"MT Ocean Star ranked first at 91% candidate confidence.","tone":"green"}]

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

NOTES = {}
SAVED_INVESTIGATIONS = {}
SETTINGS = {}

async def persist(collection, document):
    try:
        await db[collection].replace_one({"key": document["key"]}, document, upsert=True)
    except Exception:
        pass

def report_pdf(data):
    stream = io.BytesIO()
    doc = SimpleDocTemplate(stream, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=16*mm, bottomMargin=16*mm)
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#0b6175")
    styles["Heading2"].textColor = colors.HexColor("#0b6175")
    story = [Paragraph("OCEAN FORENSIC", styles["Title"]), Paragraph("Investigation Report · OF-2026-001", styles["Heading2"]), Spacer(1, 8)]
    story.append(Paragraph("Satellite & AIS Intelligence for Oil Spill Source Attribution", styles["Normal"]))
    story.append(Spacer(1, 12))
    spill = data["spill"]
    story.append(Paragraph("1. Spill observation", styles["Heading2"]))
    story.append(Table([["Spill ID", spill["id"]], ["Detected", spill["timestamp"]], ["Location", f'{spill["latitude"]}°N, {spill["longitude"]}°E'], ["Area", f'{spill["area"]} km²'], ["Detection confidence", f'{spill["confidence"]}%']], colWidths=[52*mm, 105*mm], style=TableStyle([["GRID",(0,0),(-1,-1),.4,colors.HexColor("#b7cbd0")],["BACKGROUND",(0,0),(0,-1),colors.HexColor("#e8f3f5")],["VALIGN",(0,0),(-1,-1),"TOP"]])))
    story.append(Spacer(1, 12))
    story.append(Paragraph("2. Environmental and drift evidence", styles["Heading2"]))
    env=data["environment"]
    story.append(Paragraph(f'Wind: {env["wind_speed"]} km/h {env["wind_direction"]} · Ocean current: {env["current_speed"]} knots {env["current_direction"]} · Probable source confidence: {spill["source_zone"]["confidence"]}%', styles["Normal"]))
    snapshot=Drawing(500, 135)
    snapshot.add(Rect(0,0,500,135,fillColor=colors.HexColor("#071d2a"),strokeColor=colors.HexColor("#2d6d7c")))
    snapshot.add(String(16,116,"MAP SNAPSHOT · BAY OF BENGAL / DEMO SCENE",fillColor=colors.HexColor("#8edce7"),fontSize=8))
    snapshot.add(Line(75,42,286,86,strokeColor=colors.HexColor("#4a9ab4"),strokeWidth=1))
    snapshot.add(Line(110,26,335,76,strokeColor=colors.HexColor("#4a9ab4"),strokeWidth=1))
    snapshot.add(Circle(245,72,25,fillColor=colors.HexColor("#ff9f0a"),fillOpacity=.28,strokeColor=colors.HexColor("#ff9f0a")))
    snapshot.add(String(220,39,"OBSERVED SLICK",fillColor=colors.HexColor("#ffbd51"),fontSize=7))
    snapshot.add(Circle(375,86,34,fillColor=colors.HexColor("#3bd67a"),fillOpacity=.12,strokeColor=colors.HexColor("#3bd67a")))
    snapshot.add(Circle(375,86,3,fillColor=colors.HexColor("#3bd67a"),strokeColor=None))
    snapshot.add(String(348,40,"SOURCE ZONE · 82%",fillColor=colors.HexColor("#7ee59b"),fontSize=7))
    snapshot.add(String(16,12,"Wind NE 18 km/h  ·  Current E 1.2 kt  ·  10 AIS tracks",fillColor=colors.HexColor("#8faeb6"),fontSize=7))
    story.append(snapshot)
    story.append(Spacer(1, 12))
    story.append(Paragraph("3. Candidate ranking", styles["Heading2"]))
    rows=[["Rank","Vessel","MMSI","Distance","Overall"]]
    for c in data["attribution"]["candidates"][:5]: rows.append([str(c["rank"]),c["vessel"],c["mmsi"],f'{c["distance"]} NM',f'{c["overall_score"]}%'])
    ranking_style = [["GRID",(0,0),(-1,-1),.4,colors.HexColor("#b7cbd0")],["BACKGROUND",(0,0),(-1,0),colors.HexColor("#0b6175")],["TEXTCOLOR",(0,0),(-1,0),colors.white],["ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f2f8f9")]]]
    story.append(Table(rows, colWidths=[14*mm,48*mm,38*mm,30*mm,25*mm], style=TableStyle(ranking_style)))
    story.append(Spacer(1, 12))
    story.append(Paragraph("4. Evidence timeline", styles["Heading2"]))
    story.append(Table([[e["time"], e["label"], e["detail"]] for e in data["timeline"]], colWidths=[25*mm,45*mm,105*mm], style=TableStyle([["GRID",(0,0),(-1,-1),.3,colors.HexColor("#c4d3d6")],["VALIGN",(0,0),(-1,-1),"TOP"]])))
    story.append(Spacer(1, 16))
    if data.get("notes"):
        story.append(Spacer(1, 12))
        story.append(Paragraph("5. Analyst annotations", styles["Heading2"]))
        story.append(Table([[n["target_type"], n["target_id"], n["status"], n["text"]] for n in data["notes"]], colWidths=[23*mm,38*mm,25*mm,87*mm], style=TableStyle([["GRID",(0,0),(-1,-1),.3,colors.HexColor("#c4d3d6")],["VALIGN",(0,0),(-1,-1),"TOP"]])))
    story.append(Paragraph("Investigation conclusion", styles["Heading2"]))
    story.append(Paragraph("MT Ocean Star is ranked #1 with 91% candidate confidence based on the available evidence. This is an analytical attribution based on available satellite, environmental and AIS evidence and should not be treated as definitive proof without further investigation.", styles["Normal"]))
    doc.build(story)
    return stream.getvalue()

@api.get("/")
async def root(): return {"service":"Ocean Forensic API","status":"online","demo":True}
@api.get("/spills")
async def spills(): return [SPILL]
@api.get("/spills/{spill_id}")
async def spill(spill_id: str):
    if spill_id != SPILL["id"]:
        raise HTTPException(status_code=404, detail="Spill not found")
    return SPILL
@api.post("/spills/detect")
async def detect(file: Optional[UploadFile] = File(None)): return {**SPILL, "source":"demo_sentinel_1_scene", "processed":True, "filename":file.filename if file else "demo-sentinel-1-scene.tif"}
@api.post("/drift/reconstruct")
async def drift(req: DriftRequest):
    path = [{"step":i,"lat":round(13.0827 - i*0.014,4),"lon":round(80.2707 + i*0.038,4),"label":"Observed" if i==0 else ("Source estimate" if i==8 else f"T-{i}h")} for i in range(9)]
    return {"spill_id":req.spill_id,"environment":ENV,"confidence":82,"source_zone":SPILL["source_zone"],"trajectory":path,"status":"complete"}
@api.get("/vessels")
async def vessels(): return VESSELS
@api.get("/vessels/{vessel_id}")
async def vessel_detail(vessel_id: str):
    result = next((v for v in VESSELS if v["id"] == vessel_id), None)
    if result is None:
        raise HTTPException(status_code=404, detail="Vessel not found")
    return result
@api.get("/vessels/{vessel_id}/trajectory")
async def trajectory(vessel_id: str): return (await vessel_detail(vessel_id))["trajectory"]
@api.post("/attribution/analyze")
async def analyze(weights: ScoreWeights = ScoreWeights()):
    total = sum(weights.model_dump().values()) or 100
    results=[]
    for v in VESSELS:
        base=v["score"]; score=round(base * (sum(weights.model_dump().values())/100),1) if total else base
        results.append({"rank":0,"vessel_id":v["id"],"vessel":v["name"],"mmsi":v["mmsi"],"distance":round(max(0.4, 8.7-base/13),1),"distance_score":min(98,base+2),"temporal_score":min(99,base+5),"trajectory_score":min(96,base-2 if base>10 else base),"drift_score":min(94,base-4 if base>10 else base),"behaviour_score":min(92,base-1 if base>10 else base),"overall_score":score,"explanation":v["anomaly"]})
    results.sort(key=lambda x:x["overall_score"], reverse=True)
    for i,r in enumerate(results): r["rank"]=i+1
    return {"spill_id":"OF-2026-001","weights":weights.model_dump(),"candidates":results,"confidence":results[0]["overall_score"]}
@api.get("/attribution/{spill_id}")
async def attribution(spill_id: str): return await analyze()
@api.get("/investigation/{spill_id}")
async def investigation(spill_id: str):
    if spill_id != SPILL["id"]:
        raise HTTPException(status_code=404, detail="Investigation not found")
    ranking=await analyze()
    key=f"investigation:{spill_id}"
    saved=SAVED_INVESTIGATIONS.get(key, {"key":key,"spill_id":spill_id,"saved_at":datetime.now(timezone.utc).isoformat(),"weights":ranking["weights"]})
    try:
        stored=await db.investigations.find_one({"key":key},{"_id":0})
        if stored: saved=stored
    except Exception:
        pass
    saved.update({"spill_id":spill_id,"last_accessed_at":datetime.now(timezone.utc).isoformat(),"weights":ranking["weights"]})
    SAVED_INVESTIGATIONS[key]=saved
    await persist("investigations", saved)
    try:
        stored_notes=await db.investigation_notes.find({"spill_id":spill_id},{"_id":0}).to_list(200)
        for note in stored_notes: NOTES[note["key"]]=note
    except Exception:
        pass
    return {"spill":SPILL,"environment":ENV,"vessels":VESSELS,"attribution":ranking,"timeline":TIMELINE,"notes":list(NOTES.values()),"saved_at":saved["saved_at"],"demo":True}
@api.get("/evidence/timeline")
async def evidence(): return TIMELINE
@api.get("/investigations/{spill_id}/notes")
async def get_notes(spill_id: str):
    try:
        stored=await db.investigation_notes.find({"spill_id":spill_id},{"_id":0}).to_list(200)
        for note in stored: NOTES[note["key"]]=note
    except Exception:
        pass
    return [note for note in NOTES.values() if note["spill_id"] == spill_id]
@api.post("/investigations/{spill_id}/notes")
async def add_note(spill_id: str, req: NoteRequest):
    note={"key":f"{spill_id}:{req.target_type}:{req.target_id}","spill_id":spill_id,"target_type":req.target_type,"target_id":req.target_id,"text":req.text.strip(),"status":req.status,"updated_at":datetime.now(timezone.utc).isoformat()}
    if not note["text"]: raise HTTPException(status_code=422, detail="Note text cannot be empty")
    NOTES[note["key"]]=note
    await persist("investigation_notes", note)
    return note
@api.get("/investigations/{spill_id}/settings")
async def get_settings(spill_id: str):
    key=f"settings:{spill_id}"
    try:
        stored=await db.investigation_settings.find_one({"key":key},{"_id":0})
        if stored: SETTINGS[key]=stored
    except Exception:
        pass
    return SETTINGS.get(key, {"key":key,"spill_id":spill_id,"weights":ScoreWeights().model_dump()})
@api.post("/investigations/{spill_id}/settings")
async def save_settings(spill_id: str, weights: ScoreWeights):
    key=f"settings:{spill_id}"
    saved={"key":key,"spill_id":spill_id,"weights":weights.model_dump(),"updated_at":datetime.now(timezone.utc).isoformat()}
    SETTINGS[key]=saved
    await persist("investigation_settings", saved)
    return saved
@api.post("/investigations/{spill_id}/vessel-evidence")
async def save_vessel_evidence(spill_id: str, evidence: VesselEvidenceRequest):
    doc={"key":f"{spill_id}:{evidence.vessel_id}","spill_id":spill_id,"vessel_id":evidence.vessel_id,"evidence":evidence.evidence,"status":evidence.status,"updated_at":datetime.now(timezone.utc).isoformat()}
    await persist("vessel_evidence", doc)
    return doc
@api.get("/investigations/{spill_id}/vessel-evidence/{vessel_id}")
async def get_vessel_evidence(spill_id: str, vessel_id: str):
    try:
        stored=await db.vessel_evidence.find_one({"key":f"{spill_id}:{vessel_id}"},{"_id":0})
        if stored: return stored
    except Exception:
        pass
    return {"spill_id":spill_id,"vessel_id":vessel_id,"evidence":"","status":"review"}
@api.post("/reports/generate")
async def report():
    data={"title":"OCEAN FORENSIC · Investigation Report","spill":SPILL,"environment":ENV,"top_candidate":"MT Ocean Star","candidate_confidence":91,"timeline":TIMELINE,"notes":list(NOTES.values()),"disclaimer":"This is an analytical attribution based on available satellite, environmental and AIS evidence and should not be treated as definitive proof without further investigation."}
    await persist("reports", {"key":f"{SPILL['id']}:json","spill_id":SPILL["id"],"generated_at":datetime.now(timezone.utc).isoformat(),"type":"json","candidate":"MT Ocean Star"})
    return data
@api.get("/reports/{spill_id}/pdf")
async def report_download(spill_id: str):
    if spill_id != SPILL["id"]:
        raise HTTPException(status_code=404, detail="Report investigation not found")
    ranking=await analyze()
    investigation_notes=[note for note in NOTES.values() if note["spill_id"] == spill_id]
    data={"spill":SPILL,"environment":ENV,"attribution":ranking,"timeline":TIMELINE,"notes":investigation_notes}
    pdf=report_pdf(data)
    await persist("reports", {"key":f"{spill_id}:{len(pdf)}","spill_id":spill_id,"generated_at":datetime.now(timezone.utc).isoformat(),"type":"pdf"})
    return StreamingResponse(io.BytesIO(pdf), media_type="application/pdf", headers={"Content-Disposition":"attachment; filename=ocean-forensic-report.pdf"})

app.include_router(api)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=os.environ.get("CORS_ORIGINS","*").split(","), allow_methods=["*"], allow_headers=["*"])
@app.on_event("shutdown")
async def shutdown(): client.close()