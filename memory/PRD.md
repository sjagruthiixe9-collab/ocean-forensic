# OCEAN FORENSIC — Product Requirements Document

## Original problem statement
Build a full-stack working prototype called “OCEAN FORENSIC” for SIH26143: satellite and AIS intelligence for oil spill source attribution. The application must demonstrate satellite spill detection, spill characterization, backward drift reconstruction using environmental vectors, probable source-zone estimation, AIS candidate filtering, explainable vessel attribution ranking, behavior analysis, evidence timeline, and investigation report generation. It must be an interactive judge-ready application rather than a static UI, use deterministic synthetic/demo data where live data is unavailable, clearly label demo data, and avoid presenting candidate ranking as definitive proof.

## User decisions
- Database: use the preconfigured MongoDB so the prototype runs immediately in this workspace.
- Access: demo-only flow with “Enter Demo Mode”; no functional authentication required.

## Architecture decisions
- React frontend with routed command-center views and a FastAPI `/api` backend.
- MongoDB connection is retained through the workspace configuration; deterministic demo records are served through typed backend structures so the judge flow remains reliable.
- Rule-based scoring is explicit and replaceable: distance, temporal match, trajectory overlap, drift compatibility, heading/speed, and behavior anomaly.
- The map is a responsive CSS/GIS-style operational view with layer toggles, markers, tracks, vectors, source zone, spill polygon, and time slider controls.
- Synthetic datasets are intentionally deterministic and visibly marked as DEMO DATA.

## User personas
- SIH judge evaluating the full analytical workflow quickly.
- Maritime analyst reviewing source evidence and candidate explanations.
- Investigator exporting an auditable evidence package for follow-up.

## Core requirements (static)
- Dashboard with KPIs, operational map, alert, candidate ranking, drift card, and evidence timeline.
- Spill detection scene, mask, characterization, coordinates, confidence, and drift action.
- Drift reconstruction with wind/current conditions, source zone, confidence, and trajectory.
- AIS vessel registry with 10 vessels, search, positions, trajectories, and detail drawer.
- Explainable source attribution with ranking, score breakdown, and “not definitive proof” wording.
- Behavior chart and anomaly indicator for selected vessels.
- Evidence timeline with selectable event details.
- Report generation/download and report disclaimer.
- Settings view for attribution weights and demo data connectors.
- Responsive layout, meaningful states, unique `data-testid` values on key interactions and information.

## Implemented (2026-08-14)
- Replaced starter placeholder with the Ocean Forensic command center UI and eight workspace views.
- Added FastAPI endpoints for spills, detection, drift, vessels, trajectories, attribution, timeline, investigation, and reports.
- Added deterministic Chennai offshore scenario with 10 synthetic vessel records, tracks, source zone, environmental conditions, scoring, and timeline.
- Added interactive map layers, time slider, demo-load action, vessel drawer, search, ranking selection, drift reconstruction, timeline selection, settings controls, and report download.
- Added production-ready error behavior for unknown spill/vessel IDs and report failure feedback.
- Verified backend APIs with curl, frontend build with `yarn build`, and full desktop/mobile flow with browser testing.

## Prioritized backlog
### P0 remaining
- Replace deterministic demo connectors with live Sentinel-1, AIS, wind, and current adapters when credentials/data contracts are available.

### P1 remaining
- Persist uploaded scenes, investigations, settings, and generated reports in MongoDB.
- Add PDF rendering with map snapshot and branded evidence tables.
- Wire saved settings into the attribution request and show recalculated scores in the ranking view.

### P2 remaining
- Add analyst annotations and evidence notes.
- Add side-by-side satellite scene comparison and GeoTIFF metadata inspection.
- Add role-based investigator workspaces when authenticated access becomes necessary.

## Next tasks
1. Persist investigation state and user-configured score weights.
2. Add PDF report export with an embedded map snapshot.
3. Introduce provider interfaces for Sentinel-1, AIS, meteorological, and ocean-current data.