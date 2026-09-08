# OCEAN FORENSIC — PRD

## Original problem statement
SIH26143 prototype — Satellite & AIS Intelligence for Oil Spill Source Attribution. Interactive dashboard demonstrating spill detection, backward drift, source zone estimation, AIS candidate correlation, explainable attribution and investigation reports.

## User personas
- SIH judge / demo viewer — one-click "Load Demo Investigation" walkthrough
- Maritime analyst — full workflow across multiple oceans/regions
- Administrator — authentication + configuration of scoring weights

## Core requirements (static)
- Login page + demo mode
- Global (world) map + region selector across 14 maritime regions
- Rule-based, explainable attribution engine
- 8 pre-seeded investigations across major oceans/seas
- Preserve Bay of Bengal detailed demo
- Downloadable PDF investigation reports (region-aware)

## What's been implemented
- 2026-08 Base: Bay of Bengal demo, spill detection, drift, AIS, attribution, timeline, PDF, notes, settings persistence
- 2026-09 Global extension:
  - Professional login page (email/password + Enter Demo Mode, localStorage auth)
  - 14 region config with center/zoom/bounds
  - 8 investigations across Bay of Bengal, Arabian Sea, Gulf of Mexico, N Atlantic, S China Sea, Mediterranean, Indian Ocean, Pacific
  - Region selector in topbar + Global Search (regions/spills/vessels)
  - World map SVG with clickable spill markers → popup → View Investigation / Zoom To Region
  - Region filter for spill list, vessels, statistics; dynamic dashboard KPIs
  - PDF reports work for every investigation ID; Bay of Bengal workflow unchanged

## Prioritized backlog
- P1: Time slider dynamically driving vessel positions and drift on the map
- P1: Real Leaflet/Mapbox integration (currently CSS/SVG synthetic maps)
- P2: Sentinel-1 SAR + AIS + wind/current live data connectors
- P2: ML modules (segmentation, anomaly detection, drift prediction, ranking)
- P2: Multi-user auth (JWT + roles) beyond demo credentials

## Test credentials
Email: admin@oceanforensic.ai
Password: Ocean@123

## Key endpoints
POST /api/auth/login · GET /api/regions · GET /api/spills[?region] · GET /api/vessels[?region] ·
GET /api/investigation/{id} · POST /api/drift/reconstruct · POST /api/attribution/analyze ·
GET /api/statistics[?region] · GET /api/search?q= · GET /api/reports/{id}/pdf ·
POST /api/investigations/{id}/notes · POST /api/investigations/{id}/settings
