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
    ranking=await analyze()
    return {"spill":SPILL,"environment":ENV,"vessels":VESSELS,"attribution":ranking,"timeline":TIMELINE,"demo":True}
@api.get("/evidence/timeline")
async def evidence(): return TIMELINE
@api.post("/reports/generate")
async def report():
    data={"title":"OCEAN FORENSIC · Investigation Report","spill":SPILL,"environment":ENV,"top_candidate":"MT Ocean Star","candidate_confidence":91,"timeline":TIMELINE,"disclaimer":"This is an analytical attribution based on available satellite, environmental and AIS evidence and should not be treated as definitive proof without further investigation."}
    return data

app.include_router(api)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=os.environ.get("CORS_ORIGINS","*").split(","), allow_methods=["*"], allow_headers=["*"])
@app.on_event("shutdown")
async def shutdown(): client.close()