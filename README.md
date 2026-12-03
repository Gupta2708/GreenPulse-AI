<!-- ============================== HEADER ============================== -->
<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:064e3b,50:059669,100:84cc16&height=200&section=header&text=GreenPulse%20AI&fontSize=56&fontColor=ffffff&fontAlignY=36&desc=Campus-scale%20environmental%20intelligence&descAlignY=58&descSize=18" alt="GreenPulse AI banner" />
</p>

<p align="center">
  <b>Satellite heat, vegetation and land-cover data, validated models and an AHP-weighted decision engine that rank every 50 m cell of the campus by where greening helps most, plan where a given number of trees should go, and explain it all through a grounded Gemini AI Copilot and an MCP server over the same read-only data tools.</b><br/>
  Capstone project · Pilot site: Thapar Institute of Engineering &amp; Technology (TIET), Patiala, Punjab, India · 30.356° N, 76.367° E
</p>

<p align="center">
  <img src="https://img.shields.io/badge/status-MVP-059669?style=for-the-badge" alt="Status: MVP" />
  <img src="https://img.shields.io/badge/priority-AHP%20decision%20engine-65a30d?style=for-the-badge" alt="AHP decision engine" />
  <img src="https://img.shields.io/badge/AI%20Copilot-Google%20Gemini-1a73e8?style=for-the-badge" alt="AI Copilot: Google Gemini" />
  <img src="https://img.shields.io/badge/MCP-server-7c3aed?style=for-the-badge" alt="MCP server" />
  <img src="https://img.shields.io/badge/tests-131%20%2B%20135%20%2B%2019%20passing-0f766e?style=for-the-badge" alt="Tests passing" />
</p>

<p align="center">
  <a href="#-screenshots">Screenshots</a> •
  <a href="#-features">Features</a> •
  <a href="#-architecture">Architecture</a> •
  <a href="#-ai-copilot-gemini">AI Copilot</a> •
  <a href="#-mcp-server">MCP server</a> •
  <a href="#-getting-started">Getting started</a> •
  <a href="#-method">Method</a> •
  <a href="#-api-reference">API</a> •
  <a href="#-testing">Testing</a> •
  <a href="#-limitations">Limitations</a> •
  <a href="#-roadmap">Roadmap</a>
</p>

---

## 📸 Screenshots

All screenshots are captured with Playwright from the running application (real backend data). `npm run test:e2e` regenerates them in `review-screenshots/e2e/`.

<p align="center">
  <img src="docs/screenshots/overview-light.png" alt="Overview: Central Zone is the highest-priority zone at 50.44, with the zone ranking, the highest-priority 50 m cells and the decision-engine status" width="100%" />
</p>

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/overview-dark.png" alt="Overview in dark mode" /><br/><sub><b>Overview · dark mode</b></sub></td>
    <td width="50%"><img src="docs/screenshots/spatial-explorer-light.png" alt="Spatial Explorer with the 50 m cell priority layer" /><br/><sub><b>Spatial Explorer · 50 m cell priority, zone ranking</b></sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/spatial-explorer-dark.png" alt="Spatial Explorer in dark mode" /><br/><sub><b>Spatial Explorer · dark mode</b></sub></td>
    <td><img src="docs/screenshots/scenario-lab.png" alt="Scenario Lab with the four AHP weight sliders and the planting plan" /><br/><sub><b>Scenario Lab · hypothetical AHP weights and planting plan</b></sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/scenario-lab-dark.png" alt="Scenario Lab in dark mode" /><br/><sub><b>Scenario Lab · dark mode</b></sub></td>
    <td><img src="docs/screenshots/vegetation-trends.png" alt="Vegetation Trends: Sentinel-2 NDVI series" /><br/><sub><b>Vegetation Trends · Sentinel-2 2018–2025</b></sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/overview-390.png" alt="Overview at 390 px width" width="49%" /> <img src="docs/screenshots/scenario-lab-390-dark.png" alt="Scenario Lab at 390 px width in dark mode" width="49%" /><br/><sub><b>Phone width (390 px) · light and dark</b></sub></td>
    <td><img src="docs/screenshots/spatial-explorer-390.png" alt="Spatial Explorer at 390 px width" width="49%" /><br/><sub><b>Spatial Explorer · 390 px</b></sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/air-quality-drivers.png" alt="Air Quality: why is the air bad? Fire share 26% of October-November PM2.5 and PM2.5 by year with and without fires" /><br/><sub><b>Air Quality · what crop fires add to October–November PM2.5 (estimate)</b></sub></td>
    <td><img src="docs/screenshots/air-quality-fire-trend.png" alt="Air Quality: fires fell 58% since 2018-19 but observed October-November PM2.5 did not fall" /><br/><sub><b>Air Quality · fewer fires, but not cleaner air (2018–2026)</b></sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/air-quality-season-dark.png" alt="Air Quality in dark mode: Patiala daily PM2.5 in October-November 2026, observed against the model, the model without fires and CAMS" /><br/><sub><b>Air Quality · Patiala, unseen 2026 season · dark mode</b></sub></td>
    <td><img src="docs/screenshots/air-quality-tomorrow.png" alt="Air Quality: next-day unhealthy-air warning for four CPCB monitors and its skill" width="64%" /> <img src="docs/screenshots/air-quality-390-dark.png" alt="Air Quality fire trend at 390 px width in dark mode" width="33%" /><br/><sub><b>Next-day warning · 390 px dark</b></sub></td>
  </tr>
</table>

---

## 🌱 Overview

GreenPulse AI answers five practical questions for campus planners:

| # | Question | Signal used |
|:-:|---|---|
| 1 | Where is the campus hottest in summer? | Landsat land surface temperature, April–June 2014–2025 |
| 2 | Where is vegetation weak, and where is it really declining? | Sentinel-2 NDVI 2018–2025; monthly seasonal-Kendall trend test with Sen's slope |
| 3 | Where is the ground built-up or paved? | NDBI (built-up index) and a campus land-cover classifier |
| 4 | **Which 50 m cells, and which zones, should be greened first, and why?** | AHP-weighted cell priority from four criteria, with robustness checks |
| 5 | **Where should a given number of trees go?** | Planting optimiser (mixed-integer programme) using the measured cooling effect of greening |
| 6 | Why is the air so bad in October–November, and have fewer crop fires helped? | Daily PM2.5 at 24 reference monitors (CPCB, OpenAQ) 2018–2026 with NASA FIRMS fires and ERA5 weather. Regional context only; never part of the priority |

The campus was outlined in Google Earth Engine and split into **5 analysis zones** and **447 mapped 50 m × 50 m cells**, of which **403 are scored** (fragments under 1,000 m² are mapped but not scored). Every priority shows its four criterion scores, the AHP weights and the weighted points.

> [!NOTE]
> An early rule-based prototype score was replaced by the AHP-weighted ML engine (Dec 2026).
>
> The models are trained and validated offline (`backend/ml`, modules M0–M8); the API only reads their saved outputs. Modelled PM2.5/PM10 near campus and the air-quality models (B1–B4, `python -m ml.air_models`) are shown as regional context and **do not affect the priority**. No campus sensor, drone workflow or plant-species module is implemented. Guided Insights is a fixed, rule-based assistant; the optional [AI Copilot](#-ai-copilot-gemini) uses Google Gemini only to explain figures that read-only server tools return.

---

## ✨ Features

| Area | What you can do |
|---|---|
| **Overview** | Key indicators (area, green cover, NDVI, scored cells, top zone, highest-priority cell, 24-h PM2.5 as context), the zone ranking with stacked criterion points, the highest-priority 50 m cells with their robustness, decision-engine and data status, and quick insights. |
| **Spatial Explorer** | Leaflet map of the 5 zones and 447 cells. Default layer: **50 m cell priority**. Decision-engine and model layers (zone priority = mean cell priority, robustness, planting plan, summer heat, real trend, clusters, anomalies) and indicator layers (NDVI, green cover, tree cover, NDVI change, built-up, NDBI, plantable potential, NDWI). Clicking a cell shows its full model profile (priority and rank, criterion points with raw values, robustness, trend, heat, cluster, anomaly, plan, TOPSIS rank); clicking a zone shows its mean priority and criteria. Zone ranking table with zone and cell CSV exports. |
| **Vegetation Trends** | Sentinel-2 zone or 50 m cell series and a separate Landsat context series; NDVI or green cover; baseline vs latest, absolute and relative change, improving/declining/stable status with the threshold shown; CSV export. |
| **Air Quality** | Seven sections. **Now:** modelled PM2.5/PM10 near campus (Open-Meteo / CAMS regional estimate) with 24H/48H/7D history, refresh and honest freshness. **Why is the air bad?:** the fire share of October–November PM2.5 (model estimate) and the weather share, with PM2.5 by year with and without fires. **Fewer fires, cleaner air?:** fires vs smoke 2018–2026 with trend tests. **This season:** observed, model, model without fires and CAMS for one CPCB monitor in the unseen 2026 season. **Tomorrow:** next-day unhealthy-air probability per monitor (latest day in the dataset, not a live forecast) and its skill. **Trees and air:** PM2.5 removed by campus trees and the planting plan (estimate, low–high). **How we tested it:** error against baselines, limits and data sources. Context only; it never changes the priority. |
| **Zone Comparison** | Compare 2–3 zones on mean priority, cells in the top 40, the four criterion scores and descriptive indicators, with spreads, grouped criterion bars, criterion-point stacks, Sentinel-2 NDVI history, a deterministic interpretation and CSV export. |
| **Scenario Lab** | Hypothetical weights: four AHP weight sliders (normalised to 100%), recomputed in the browser over the 403 scored cells — cell ranks, zone means, top-40 overlap and Spearman rank correlation against the official ranking. Labelled "hypothetical scenario" and never changes the official ranking. **Planting panel:** choose 50 / 100 / 200 / 500 / 1,000 trees and see the optimised sites, trees by zone and expected cooling; show the plan on the map or export it as CSV. |
| **Models & validation** | How each model was built and tested: key findings, model cards (method, data, validation, baseline, metrics, verdict, limits — including negative results), the AHP weights and judgements, robustness checks and the figures. |
| **Insights & Methodology** | Traceable insights (each lists its source fields), the rule-based Guided Insights assistant (fixed questions; out-of-scope questions such as species choice or air-quality forecasts get an explicit "Not answered"), the full method, data sources, interpretation limits, future scope, and exports. |
| **AI Copilot** | Floating "Ask Copilot" button and chat panel (Google Gemini). Knows the current page, selected zone or cell, map layer, trend settings, compared zones and hypothetical Scenario Lab weights; answers through 17 read-only data tools; shows real tool progress, source chips, key figures and tables built from server data, flags figures it could not match to the evidence, shows which model answered, and suggests follow-ups. Stop, retry, new chat and clear chat; can be switched off in Settings. |
| **MCP server** | The same 17 read-only tools exposed over the Model Context Protocol (stdio), for Claude Desktop, Claude Code, MCP Inspector or any MCP-compatible agent. |
| **Exports & report** | Zone ranking, cell priority and planting-plan CSVs (with method, AHP weights and consistency ratio), comparison/trend/scenario CSVs, an analysis snapshot JSON, and a print-friendly report page. CSVs carry source, unit and date metadata and are protected against spreadsheet formula injection. |
| **Theme & settings** | Light / Dark / System theme with a one-click header switch, applied before first paint and persisted locally; reduced-motion, background-refresh, map scroll-zoom and AI Copilot preferences; reset. |
| **Guided demo** | An optional five-step, non-blocking tour (Next / Back / Skip / Finish). It never starts by itself; once finished, the overview offers "Replay guided demo", and focus returns to where it was. |

---

## 🛠️ Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite 6, plain CSS with design tokens, Inter (self-hosted via `@fontsource-variable/inter`) |
| Maps | Leaflet, React Leaflet (OpenStreetMap tiles; darkened with a CSS filter in dark mode) |
| Charts | Recharts |
| Motion & icons | CSS transitions and keyframes (switched off under reduced motion), Lucide |
| Backend | FastAPI, Uvicorn, pandas, NumPy, Requests |
| Models (offline, `backend/ml`) | scikit-learn, SciPy (HiGHS MILP), statsmodels-style trend tests, optional XGBoost + SHAP (Colab); outputs saved to `backend/data/ml` |
| Earth observation | Google Earth Engine exports (Sentinel-2, Landsat, Dynamic World) |
| Air quality | Open-Meteo Air Quality API (CAMS) |
| AI Copilot | Google Gemini through the official `google-genai` SDK (backend only, native function calling run by the server), `python-dotenv` |
| MCP | Official Python MCP SDK (`mcp`), stdio transport |
| Tests | pytest + FastAPI TestClient + MCP client; Vitest + Testing Library; Playwright + axe-core |

---

## 🏗️ Architecture

```mermaid
flowchart LR
    subgraph EO["🛰️ Offline: Google Earth Engine"]
        S2["Sentinel-2<br/>NDVI 2018–2025, monthly"]
        LS["Landsat<br/>NDVI + summer LST"]
        LC["Land-cover<br/>training points"]
        GRID["50 m grid<br/>447 cells"]
    end

    subgraph RAW["📁 backend/data/raw (CSV)"]
        CSV[("Campus, zone,<br/>history and cell CSVs")]
    end

    subgraph ML["🧠 Offline: backend/ml (M0–M8)"]
        MODELS["Trends · clusters · anomalies ·<br/>forecast · land cover · heat island"]
        DEC["M8 decision engine<br/>AHP priority · robustness · planting MILP"]
    end

    OUT[("📊 backend/data/ml<br/>cell_priority, plans, summaries, figures")]
    OM["🌐 Open-Meteo<br/>Air Quality API"]
    GEM["✨ Google Gemini API"]

    subgraph BE["⚙️ FastAPI backend"]
        DL["data_loader.py<br/>load and sanitise CSVs"]
        ENG["engine.py<br/>reads the decision engine"]
        SP["spatial.py<br/>cells → GeoJSON"]
        EA["external_apis.py<br/>PM fetch, validation, cache"]
        API["main.py<br/>REST endpoints"]
        AIR["air.py<br/>reads the air-quality models"]
        TOOLS["ai/tools.py<br/>17 read-only tools"]
        AGENT["ai/agent.py<br/>Gemini function calling"]
        MCPS["mcp_server.py<br/>MCP (stdio)"]
    end

    subgraph FE["🖥️ React + Vite frontend"]
        UI["Overview · Spatial Explorer · Trends · Air Quality ·<br/>Comparison · Scenario Lab · Models · Insights"]
        COP["AI Copilot panel"]
        GEO[("public/thapar_zones.geojson")]
    end

    EXT["🔌 MCP clients<br/>Claude Desktop · Claude Code · Inspector"]

    S2 & LS & LC & GRID --> CSV --> MODELS --> DEC --> OUT
    CSV --> DL --> SP
    OUT --> ENG
    OUT --> AIR
    OM <--> EA
    ENG & SP & EA & AIR --> API -- JSON --> UI
    ENG & SP & EA & AIR --> TOOLS
    COP -- "/api/ai/chat" --> AGENT <--> GEM
    AGENT --> TOOLS
    EXT <-- "JSON-RPC over stdio" --> MCPS --> TOOLS
    GEO --> UI
```

### Air-quality refresh

Modelled PM is context only, so a refresh updates the air-quality figures and never the ranking:

```mermaid
sequenceDiagram
    autonumber
    participant UI as React app
    participant API as FastAPI
    participant C as Local cache (10 min)
    participant OM as Open-Meteo

    UI->>API: GET /dashboard (engine, summary, history; initial load)
    UI->>API: GET /api/spatial/cells, /api/plan?trees=N, /zones/landsat-history (independent)
    loop Manual refresh, or every ~12 min while the tab is visible and online
        UI->>API: GET /api/environment/current[?refresh=true]
        API->>C: Cache younger than 10 min?
        alt Fresh cache
            C-->>API: provider data  →  freshness "cached"
        else Expired / forced
            API->>OM: hourly pm10, pm2_5
            alt Provider OK
                OM-->>API: data → validated → cache  →  "live"
            else Provider down
                C-->>API: last good data  →  "cached" or "stale" (or "unavailable")
            end
        end
        API-->>UI: environment (priority unchanged)
    end
```

The frontend shares one in-flight refresh between callers, ignores responses older than the data already displayed, aborts requests on unmount, keeps the last good data visible when a refresh fails, and pauses background refresh when the tab is hidden or offline.

### Project structure

```text
GreenPulse-AI/
├── backend/
│   ├── app/                 # main, config, data_loader, engine, ml_results, spatial, external_apis, schemas
│   │   ├── ai/              # Copilot: settings, provider, tools, context, prompts, agent, verify, runs, routes
│   │   └── mcp_server.py    # MCP server over the same tool registry
│   ├── mcp_server.py        # MCP launcher usable from any working directory
│   ├── .env.example         # Copilot settings template (copy to .env, which is git-ignored)
│   ├── ml/                  # offline model pipeline M0–M8 (python -m ml run)
│   ├── data/raw/            # Earth Engine and OpenAQ CSV exports (committed)
│   ├── data/ml/             # saved model outputs and figures read by the API (committed)
│   ├── data/processed/      # Runtime outputs and cache (git-ignored)
│   ├── tests/               # pytest suite (no live network or Gemini calls)
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── public/              # thapar_zones.geojson, favicon
│   ├── src/
│   │   ├── App.jsx          # routing, selection, comparison/scenario state
│   │   ├── api.js           # API client with timeouts and abort
│   │   ├── context/         # theme, preferences and the Copilot conversation
│   │   ├── hooks/           # data loading/refresh, hash routing, focus trap
│   │   ├── lib/             # formatting, priority and scenario maths, insights, assistant, Copilot context, safe Markdown, CSV
│   │   ├── components/      # views, the Copilot launcher/panel and shared UI
│   │   └── styles/          # tokens.css (design tokens), app.css, copilot.css
│   ├── e2e/                 # Playwright workflow, Copilot and accessibility tests
│   └── package.json
├── gee/                     # Earth Engine export scripts
├── docs/                    # Project context, model results, plans and screenshots/
└── README.md
```

---

## 🤖 AI Copilot (Gemini)

The Copilot explains the evidence the application already holds. It uses **native Gemini function calling**: Gemini decides which **read-only tool** is relevant, only the backend runs tools (using the same services as the dashboard), and their results go back to Gemini as data. The Copilot does not go through MCP.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant UI as Copilot panel (React)
    participant API as FastAPI /api/ai/chat
    participant G as Google Gemini<br/>(primary, optional fallback)
    participant T as Tool registry (ai/tools.py)
    participant S as GreenPulse services

    U->>UI: Question
    UI->>API: question + recent turns + page context (IDs and settings only)
    API->>API: validate context against the datasets; server-owned instructions
    loop At most 4 tool calls
        API->>G: conversation + 17 tool declarations
        G-->>API: function_call(name, args)
        API->>T: validate args (Pydantic), allowlisted tools only
        T->>S: decision engine · model results · cached air quality · spatial cells · allowlisted docs
        S-->>T: data
        T-->>API: payload + evidence + key figures + table/series
        API->>G: function_response(payload)
    end
    G-->>API: final answer
    API->>API: check every figure against the tool results; strip links and HTML
    API-->>UI: answer, sources, key figures, table/sparkline, model used, follow-ups
    Note over UI,API: While waiting, the panel polls GET /api/ai/chat/{id}/progress<br/>("Asking Gemini", the tool actually running, "Generating answer")
```

### Tool registry (shared by the Copilot and the MCP server)

| Tool | Arguments | Returns |
|---|---|---|
| `get_campus_overview` | — | Area, green cover, average NDVI, vegetation classes, zones, 50 m cells |
| `get_zone_rankings` | — | Zone ranking from the decision engine: mean cell priority, the four criteria, top-40 cells, drivers, top cells |
| `get_zone_details` | `zone_id` | One zone's priority, criteria with AHP weights and points, top cells, planned trees and indicators |
| `compare_zones` | `zone_ids` (2–3) | Zones side by side, with the criteria that explain the priority gap |
| `get_vegetation_history` | `dataset` (sentinel2 / landsat), `unit`, `zone_id` or `cell_id` | Sentinel-2 **or** Landsat history (never merged) |
| `get_air_quality_context` | — | Now: modelled PM2.5/PM10 near campus (regional estimate), 24-hour means and window, freshness (context only) |
| `get_air_quality_drivers` | `station` (optional) | B1: fire share of October–November PM2.5 (estimate), SHAP shares, error against baselines; with a station, its unseen 2026 season |
| `get_fire_trend` | — | B4: fires, PM2.5 from fires and other PM2.5 by year 2018–2026, changes, Mann-Kendall p-values |
| `get_smoke_warning` | — | B2: next-day unhealthy-air probability per CPCB monitor for the latest day in the dataset (not a live forecast) and its skill |
| `get_tree_air_benefit` | — | B3: PM2.5 removed by campus trees and the planting plan (estimate, low–high range) |
| `get_spatial_cell_details` | `cell_id` | One cell's indicators, parent zone, and its priority and rank if scored |
| `get_scoring_methodology` | — | The four criteria, AHP weights and consistency ratio, robustness tests, zone rule, limitations |
| `get_scenario_comparison` | four weights (0–100) | Hypothetical re-weighting of the four criteria (labelled hypothetical) |
| `get_ml_results` | — | Key findings and model cards for every module |
| `get_cell_ml_profile` | `cell_id` | A scored cell's full profile: priority, criteria, robustness, trend, cluster, anomaly, heat, plan |
| `get_planting_plan` | `trees` | The optimised plan for a precomputed tree budget: sites, trees by zone, expected cooling |
| `get_project_methodology` | `query` | Keyword search over allowlisted sections of this README and `docs/` |

Every tool is read-only, has a strict Pydantic argument model, a bounded response and a list of source references (`evidence`). There is no shell, SQL, URL or file-path access.

- **Grounding:** the server writes the system instructions (the client cannot send one). Gemini must fetch values with tools, keep Sentinel-2 and Landsat apart, keep hypothetical scenario results separate from the official AHP ranking, treat air quality as context, call fire shares and tree removals estimates, and refuse claims the project cannot support (campus sensors, AQI forecasts, drone validation, species choice, verified planting sites, causal cooling). Key figures, tables and the trend sparkline in the panel are built from tool results, not model text. Numbers in the answer that cannot be matched to the evidence are listed under the answer.
- **Context:** page, selected zone or cell, map layer, trend dataset/unit/metric, compared zones, air-quality range and monitor, and Scenario Lab weights (shared on the Scenario Lab, or elsewhere once changed). The backend validates every ID; client numbers never replace server calculations. Each question shows the context it was asked with.
- **Safety:** answers are rendered as text-only Markdown (no HTML, no links). Requests are size-limited (64 kB, 2,000-character questions), throttled per client (12 per minute, 2 at a time), bounded in history and time, and cancelled on the server when you press Stop or leave.
- **Privacy:** questions, recent turns and a short page description go to Google Gemini. The key stays on the server. Conversations live only in the tab's memory. Turning the Copilot off in Settings hides it, stops any running answer, and sends nothing further.
- **Models:** the primary (`GEMINI_MODEL`) answers by default. If it is out of quota, rate-limited, unavailable, overloaded or too slow, the optional `GEMINI_FALLBACK_MODEL` is tried once, reusing any data tools already run; key and request errors never switch models. A model that returned 429, 404 or 503 is paused for a while (Google's retry delay, capped at an hour) so it is not called repeatedly. Every answer records the model that produced it; the panel header, the answer footer ("Answered by …, fallback because …") and Settings show it. 429 errors show Google's quota detail (limit, model, quota type).

---

## 🔌 MCP server

`backend/app/mcp_server.py` is an actual [Model Context Protocol](https://modelcontextprotocol.io) server built with the official Python MCP SDK. It exposes the **same tool registry** as the Copilot (same names, descriptions, JSON schemas, argument validation and handlers), so there is one implementation of every tool and no duplicated business logic.

```mermaid
flowchart LR
    subgraph Clients["MCP clients"]
        CD["Claude Desktop / Claude Code"]
        MI["MCP Inspector"]
        AG["Any MCP-compatible agent"]
    end
    subgraph Backend["backend/"]
        MCP["app/mcp_server.py<br/>tools/list · tools/call"]
        REG["app/ai/tools.py<br/>TOOLS registry (17, read-only)"]
        SVC["engine · ml_results · air · external_apis<br/>spatial · methodology"]
        AGENT["app/ai/agent.py<br/>Gemini function calling"]
    end
    UI["React Copilot panel"] -- "POST /api/ai/chat" --> AGENT
    AGENT <--> GEM["Google Gemini API"]
    Clients -- "JSON-RPC over stdio" --> MCP
    MCP --> REG
    AGENT --> REG
    REG --> SVC
```

| | Native Gemini function calling | MCP server |
|---|---|---|
| Used by | The in-app AI Copilot | External MCP clients (Claude Desktop, Claude Code, MCP Inspector, agents) |
| Code | `app/ai/agent.py`, `app/ai/routes.py` | `app/mcp_server.py` |
| Transport | HTTPS between FastAPI and the Gemini API | JSON-RPC over stdio |
| Who decides which tool | Gemini; the backend validates and runs it | The MCP client's model; the server validates and runs it |
| Tools | `app/ai/tools.py` (shared) | `app/ai/tools.py` (shared) |
| Needs a Gemini key | Yes | No |

Each MCP tool is annotated `readOnlyHint: true, destructiveHint: false, idempotentHint: true`. A successful call returns `{tool, data, evidence}` as both text and structured content; invalid arguments, unknown zones or cells and unknown tools return an MCP tool error (`isError: true`) with a readable message, never a traceback.

**Run it** (from `backend/`):

```powershell
.\.venv\Scripts\python.exe -m app.mcp_server        # macOS/Linux: .venv/bin/python -m app.mcp_server
```

**Claude Desktop / Claude Code configuration** (use absolute paths):

```json
{
  "mcpServers": {
    "greenpulse-ai": {
      "command": "C:/path/to/GreenPulse-AI/backend/.venv/Scripts/python.exe",
      "args": ["C:/path/to/GreenPulse-AI/backend/mcp_server.py"]
    }
  }
}
```

With Claude Code you can also run `claude mcp add greenpulse-ai -- <python> <path>/backend/mcp_server.py`. To explore the tools interactively: `npx @modelcontextprotocol/inspector <python> <path>/backend/mcp_server.py`.

---

## 🚀 Getting started

### Prerequisites

- **Python 3.10 or newer** (tested with 3.12). The code uses `X | None` type hints, so Python 3.9 cannot import it.
- **Node.js 20+** and npm (tested with Node 24.3).
- Optional: a **Google Gemini API key** from [Google AI Studio](https://aistudio.google.com/apikey) for the AI Copilot.

### 1. Backend (terminal 1)

```powershell
cd backend
py -3.12 -m venv .venv                      # or: python3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

On macOS/Linux use `.venv/bin/python` instead of `.\.venv\Scripts\python.exe`. While editing backend code, add `--reload --reload-dir app` (run it in an interactive terminal; see [Troubleshooting](#-troubleshooting)).

### 2. Frontend (terminal 2)

```powershell
cd frontend
npm ci
npm run dev                                 # serves http://127.0.0.1:5173 (see vite.config.js)
```

### 3. Gemini AI Copilot (optional)

```powershell
cd backend
Copy-Item .env.example .env                 # macOS/Linux: cp .env.example .env
# edit .env: set GEMINI_API_KEY (and optionally GEMINI_MODEL / GEMINI_FALLBACK_MODEL)
```

`backend/.env` is git-ignored and re-read automatically when it changes. Open **Settings → AI Copilot → Check connection** to verify the key and both models with free model lookups (nothing is generated). Without a key the dashboard works normally and the Copilot explains that its configuration needs attention.

### 4. MCP server (optional)

No extra setup: it uses the backend virtual environment and data. See [MCP server](#-mcp-server) for the command and client configuration.

### 5. Open

| Service | URL |
|---|---|
| Dashboard | http://127.0.0.1:5173 |
| API | http://127.0.0.1:8000 |
| Interactive API docs | http://127.0.0.1:8000/docs |

### Configuration

| Variable | Where | Default | Purpose |
|---|---|---|---|
| `VITE_API_BASE_URL` | frontend | `http://127.0.0.1:8000` | API location |
| `GREENPULSE_CORS_ORIGINS` | backend | `http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173` | Comma-separated allowed browser origins |
| `GREENPULSE_OPEN_METEO_URL` | backend | Open-Meteo endpoint | Point at an unreachable URL to demonstrate offline behaviour |
| `GEMINI_API_KEY` | `backend/.env` | empty | Gemini API key for the AI Copilot. Never put it in the frontend. |
| `GEMINI_MODEL` | `backend/.env` | `gemini-3.5-flash-lite` | Primary Gemini model |
| `GEMINI_FALLBACK_MODEL` | `backend/.env` | empty (none) | Optional second model (e.g. `gemini-3.1-flash-lite`), tried once when the primary is out of quota, rate-limited, unavailable, overloaded or too slow |
| `AI_ASSISTANT_ENABLED` | `backend/.env` | `true` | `false` hides the Copilot and refuses chat requests |
| `AI_MAX_TOOL_CALLS` | `backend/.env` | `4` | Data tool calls per question (0–4) |
| `AI_MAX_HISTORY_MESSAGES` | `backend/.env` | `12` | Earlier messages sent with a question (0–20) |
| `AI_TIMEOUT_SECONDS` | `backend/.env` | `30` | Time limit for one answer (5–120) |

See [`backend/.env.example`](backend/.env.example) for a commented template with placeholders. Process environment variables override the file.

### Deep links

Views use hash routes, so browser back/forward works: `#/overview`, `#/map`, `#/trends`, `#/air-quality`, `#/compare`, `#/scenario`, `#/models`, `#/insights`, `#/report`. The map keeps its state in the URL, e.g. `#/map?layer=priority&zone=Z03`. The older `#/ml` route opens Models & validation, and `?layer=ndvi` still opens the map on that layer.

---

## 🧮 Method

An early rule-based prototype score was replaced by the AHP-weighted ML engine (Dec 2026). The engine is the M8 module of the offline pipeline (`backend/ml/decision.py`); the API reads its saved outputs (`backend/app/engine.py`) and never re-trains.

**Unit.** 403 scored 50 m cells (447 mapped; fragments under 1,000 m² are not scored).

**Criteria** — each robust-scaled to 0–100 across the scored cells (5th–95th percentile, clipped); higher means greening is more needed:

| Criterion | Measured as | AHP weight |
|---|---|:-:|
| Summer heat | Mean April–June land surface temperature 2014–2025 (Landsat) | **0.3509** |
| Vegetation deficit | 1 − mean Sentinel-2 NDVI 2018–2025 | **0.3509** |
| Confirmed decline | NDVI loss rate, counted only where the monthly seasonal-Kendall test is significant and the annual Sen slope is also negative (152 cells) | **0.1891** |
| Built-up | Normalised Difference Built-up Index (NDBI) 2025 | **0.1091** |

```text
Cell priority = 0.3509·Heat + 0.3509·VegetationDeficit + 0.1891·ConfirmedDecline + 0.1091·BuiltUp     (0–100)
Zone priority = area-weighted mean of the priorities of its 50 m cells
```

- **Weights** come from pairwise AHP judgements (`backend/ml/decision_config.json`); consistency ratio **0.0038** (acceptable below 0.10).
- **Robustness:** 2,000 Monte Carlo weight draws (Dirichlet around the AHP weights) give a median Spearman rank correlation of **0.991** with the base ranking and a mean top-40 Jaccard overlap of 0.75; **27 cells** stay in the top 40 in at least 80% of draws. Each cell carries its top-40 probability and 5th–95th percentile rank.
- **Cross-checks:** TOPSIS with the same weights correlates 0.977 with the AHP ranking; equal weights correlate 0.971.
- **Zone ranking:** Central (Z03) 50.44 · South-West (Z05) 45.05 · North-East (Z02) 44.20 · South-East (Z04) 40.73 · North-West (Z01) 39.43.
- **Planting plan:** a mixed-integer programme (SciPy / HiGHS) chooses how many trees go in which cells to maximise priority-weighted cooling, with at least 10 trees per site, space per cell from the land-cover classifier, and no zone above 40% of the trees. Plans are precomputed for 50, 100, 200 (default), 500 and 1,000 trees. Expected cooling uses the campus panel estimate (−0.37 °C per +0.1 NDVI, 95% CI 0.27–0.47). The 200-tree plan: 9 sites, −0.35 °C on average in planted cells, +5.3% benefit over planting the highest-priority cells first.
- **Supporting models:** see the table below. Each campus model has a model card on the Models & validation page; full results are in [`docs/2026-11-27-ml-phase2-results.md`](docs/2026-11-27-ml-phase2-results.md).
- **Scenario Lab** re-weights the same four criteria in the browser; results are labelled hypothetical and never change the official ranking.
- **Air quality** (Open-Meteo / CAMS now-values and the air-quality models B1–B4) is regional context and is **not** a criterion: monitors and a regional model cannot tell 50 m cells apart.
- **Missing inputs** are never scored as zero: unscored cells show "Not scored".

### Models

The models are trained and tested offline by `python -m ml run` (campus models) and `python -m ml.air_models` (air-quality models B1–B4), run from `backend/` with fixed random seeds. The API reads only their saved results in `backend/data/ml/`; no fitted model files are stored, because rerunning the pipeline reproduces them.

| # | Model | Method | Code | Saved output | Key result | In the app |
|:-:|---|---|---|---|---|---|
| M1 | Vegetation trend | Mann-Kendall + Sen's slope (annual), seasonal Kendall (monthly, 84 months per cell) | `ml/trends.py` | `cell_trends.csv`, `cell_monthly_trends.csv` | 30 significant annual declines where ~10 are expected by chance; 152 cells with a confirmed monthly decline; Sentinel-2 vs Landsat slopes agree (r = 0.84) | "Confirmed decline" criterion, "Real trend" layer |
| M2 | Data-driven zones | K-Means (2 clusters), checked with GMM | `ml/clustering.py` | `cell_clusters.csv` | Clusters split cells by trajectory, not greenness; stable (ARI 0.96), near-zero match with the 5 drawn zones (ARI 0.03) | "Clusters" layer, cell profile |
| M3 | Unusual cells | Isolation Forest | `ml/anomalies.py` | `cell_anomalies.csv` | 21 cells flagged; top-20 shortlist stable across seeds (Jaccard 0.93) | "Anomalies" layer, cell profile |
| M4 | Next-season NDVI | Random Forest, gradient boosting, XGBoost (Colab) vs persistence | `ml/forecast.py` | `forecast_predictions_2025.csv` | Absolute NDVI: 9% better than persistence, also on unseen blocks. Relative NDVI: no model beats persistence (reported negative result) | Model card |
| M5 | Land cover (10 m) | Random Forest / gradient boosting on seasonal, radar and texture features, spatial-block CV | `ml/gee_models.py`, `gee/01_landcover_classifier.js` | `cells_landcover_classifier.csv` | 0.79–0.80 accuracy in cross-validation; 19–20 points better than Dynamic World and 13–15 better than ESA WorldCover on the same test points | Plantable space per cell in the planting plan |
| M6 | Heat island | City LST model (spatial-block CV, SHAP) and campus panel with cell and year fixed effects | `ml/gee_models.py`, `gee/02_lst_heat_cells.js` | `cells_heat.csv`, `heat_summary.json` | +0.1 NDVI ≈ −0.37 °C summer surface temperature (95% CI 0.27–0.47) | "Summer heat" criterion, cooling in the planting plan |
| M8 | Decision engine | AHP weights, Monte Carlo robustness, TOPSIS cross-check, MILP planting optimiser (SciPy / HiGHS) | `ml/decision.py` | `cell_priority.csv`, `planting_*.csv`, `decision_summary.json` | Consistency ratio 0.0038; median rank correlation 0.991 over 2,000 weight draws; 200-tree plan +5.3% over greedy | The priority on every page, Scenario Lab, planting plan |
| B1 | What drives daily PM2.5 | Gradient boosting on fires, weather and calendar vs station-month average, linear model (ridge) and CAMS; leave one whole year out, plus a strict forward test on the unseen October–November 2026 season | `ml/air_models.py` (data: `ml/air_data.py`, `gee/04_firms_fires_punjab.js`) | `air_summary.json`, `air_pm25_holdout_2026.csv`, `air_burn_season_by_year.csv` | 17,666 station-days at 24 monitors. Mean error 16.6 µg/m³ (R² 0.38) vs 19.6 for the station-month average, 19.2 ridge, 28.3 CAMS; Oct–Nov 21.7 vs 26.6; unseen 2026 season 18.8 (R² 0.48) vs 22.9. Beats the average in 8 of 9 burning seasons. Fires add an estimated 26% of Oct–Nov PM2.5 (16.8 µg/m³; Patiala 20.7; smoky days 28.4); SHAP: weather 36%, season 29%, fires 21% | Air Quality page ("Why is the air bad?", "This season", "How we tested it"), Copilot |
| B2 | Next-day unhealthy-air warning (PM2.5 > 60 µg/m³) | Gradient-boosting classifier vs "same as today" and CAMS next-day value | `ml/air_models.py` | `air_warning_holdout_2026.csv`, `air_summary.json` | AUC 0.93; F1 0.78 vs 0.77 for "same as today" and 0.56 for CAMS (CAMS false-alarm ratio 0.48). Unseen 2026 season: hit rate 0.90, F1 0.88 vs 0.89 "same as today" and 0.73 CAMS | Air Quality page ("Tomorrow"), Copilot |
| B3 | PM2.5 removed by trees | Dry-deposition estimate (velocity × concentration × leaf area, minus resuspension), low / central / high | `ml/air_models.py` | `air_summary.json` | Estimate: the 34 ha of campus canopy remove about 942 kg of PM2.5 a year (212–5,889 kg); the 200-tree plan adds about 13.9 kg a year (3.1–86.6 kg). Greening is mainly a cooling measure with an air-quality co-benefit | Air Quality page ("Trees and air"), Copilot |
| B4 | Fewer crop fires, cleaner air? | Mann-Kendall + Sen's slope on yearly Oct–Nov means at the 4 CPCB monitors; fire contribution from the B1 leave-one-year-out models | `ml/air_models.py` | `air_burn_season_by_year.csv`, `air_summary.json` | 2018–19 to 2025–26: fires within 200 km −58% (p = 0.048), PM2.5 from fires −26% (estimate), observed PM2.5 +1.8% (p = 0.92), other PM2.5 +14%. Fewer crop fires have not meant cleaner October–November air | Air Quality page ("Fewer fires, cleaner air?"), Copilot |

The B rows are the air-quality models (Part B). They describe regional air at reference monitors, so they are context for the campus and never change the priority. Fire shares are the model's attribution (the same days predicted with and without fire features), not proof of cause; the warning is tested on past data with observed next-day weather, so a live version would be somewhat less accurate. Cards B1–B4 and figures 20–24 are on the Models & validation page; full results are in [`docs/2026-11-27-ml-phase2-results.md`](docs/2026-11-27-ml-phase2-results.md) (M9).

---

## 📂 Datasets

| File (in `backend/data/raw/`) | Source | Status |
|---|---|:-:|
| `thapar_campus_summary.csv` | Earth Engine | Required |
| `thapar_zone_ndvi_green_cover.csv` | Sentinel-2 | Required |
| `thapar_zone_land_cover.csv` | Dynamic World | Required |
| `thapar_historical_zone_ndvi_2018_2025.csv` | Sentinel-2 (Oct–Dec) | Required |
| `thapar_50m_master_current_2025.csv` | Earth Engine, 50 m grid | Optional |
| `thapar_50m_historical_ndvi_2018_2025.csv` | Sentinel-2, 50 m grid | Optional |
| `thapar_landsat_historical_zone_ndvi_2014_2025.csv` | Landsat annual composites | Optional |
| `openaq_location_5544_measurments.csv` | OpenAQ station export (reference only; not used in the priority) | Optional |
| `backend/data/raw/gee/*.csv` | Earth Engine exports for the models (monthly NDVI, LST, land-cover features) | Model pipeline |
| `backend/data/raw/air/cpcb/*` | CPCB CAAQMS continuous monitors (Patiala, Ludhiana, Khanna, Mandi Gobindgarh): hourly raw (gz), quality-checked daily 2017–2026 | Air-quality models |
| `backend/data/raw/air/pm25_daily.csv`, `stations.csv` | Daily PM2.5 at 24 reference monitors: CPCB (12,045 station-days) and OpenAQ (5,621 station-days; Punjab, Haryana, Chandigarh, Himachal) | Air-quality models |
| `backend/data/raw/air/gp_firms_fires_2018_2026.csv.gz`, `fire_features_daily.csv` | NASA FIRMS MODIS active fires (1,158,225 detections), counted within 50/100/200 km and upwind of each monitor | Air-quality models |
| `backend/data/raw/air/weather_daily.csv` | ERA5 reanalysis daily weather incl. boundary-layer height (Open-Meteo archive) | Air-quality models |
| `backend/data/raw/air/cams_daily.csv` | CAMS global model PM2.5 (from August 2022), used as a baseline | Air-quality models |
| `backend/data/raw/air/air_dataset.csv` | The joined modelling table built by `ml/air_data.py` | Air-quality models |
| `backend/data/ml/*` | Saved model outputs: `cell_priority.csv`, `planting_plan.csv`, `planting_budget_curve.csv`, `decision_summary.json`, model summaries and figures | Required for the priority |
| `frontend/public/thapar_zones.geojson` | Earth Engine zone polygons | Optional |

Generated at runtime in `backend/data/processed/` (git-ignored): `open_meteo_recent_hourly.csv`, `open_meteo_last_good.json`, `dashboard_summary.json`. The original datasets are never modified. `backend/data/ml/` is written only by `python -m ml run` and `python -m ml.air_models`.

---

## 📡 API reference

| Method | Endpoint | Description |
|:-:|---|---|
| `GET` | `/` | Service status |
| `GET` | `/health` | Health check with dataset availability |
| `GET` | `/summary` | Campus summary |
| `GET` | `/zones/ndvi`, `/zones/land-cover`, `/zones/historical-ndvi` | Raw zone datasets |
| `GET` | `/zones/landsat-history` | Optional Landsat context with year metadata |
| `GET` | `/dashboard` | Everything the UI needs initially: summary, history, the decision engine (method, zones, top cells, plan summary, cluster labels) and dataset metadata |
| `GET` | `/api/method` | Criteria, AHP weights and judgements, consistency ratio, robustness, zone rule, disclaimer |
| `GET` | `/api/priority/zones` | Zones ranked by the area-weighted mean of their cell priorities |
| `GET` | `/api/priority/cells` | Every scored cell with criteria (raw and 0–100), priority, rank and robustness |
| `GET` | `/api/priority/cells/{cell_id}` | One cell's full profile |
| `GET` | `/api/plan?trees=50\|100\|200\|500\|1000` | Precomputed planting plan for a tree budget |
| `GET` | `/api/ml/summary`, `/api/ml/figures/{name}` | Model cards, key findings and figures |
| `GET` | `/api/air/summary` | Air-quality models B1–B4: headline figures, drivers and baselines, fire trend, warning skill, trees, limits, sources (read-only; `status: "not_run"` if the results are missing) |
| `GET` | `/api/air/season?station=Patiala` | Daily October–November 2026 (unseen season) series for one CPCB monitor: observed, model, model without fires, CAMS, upwind fires (404 for an unknown or ambiguous monitor) |
| `GET` | `/api/air/burn-seasons` | October–November means by year 2018–2026 with the fire contribution and trend tests |
| `GET` | `/api/air/warning` | Next-day unhealthy-air probability per CPCB monitor for the latest day in the dataset (not a live forecast) and its skill |
| `GET` | `/api/environment/current?refresh=` | Modelled PM: current, 24-hour means, hourly records, freshness (context only) |
| `GET` | `/api/environment/air-quality/history?hours=24..168` | Hourly PM history |
| `GET` | `/aqi/open-meteo/recent?start_date=&end_date=` | Legacy explicit date range (validated, ≤ 31 days) |
| `GET` | `/api/spatial/cells` | 50 m cells as GeoJSON (invalid geometry skipped and counted) |
| `GET` | `/api/spatial/cells/history?cell_id=…` or `?zone_id=…` | Cell NDVI history (one parameter required) |
| `GET` | `/api/ai/status?verify=` | Copilot availability, primary and fallback models, cooldowns, last model used, key configured (boolean only); `verify=true` checks both models with free model lookups |
| `POST` | `/api/ai/chat` | Ask the Copilot: `{request_id?, message, history[], context{}}` → answer, evidence, facts, visual, follow-ups, verification, model used |
| `GET` | `/api/ai/chat/{request_id}/progress` | Real progress of a running answer |
| `POST` | `/api/ai/chat/{request_id}/cancel` | Stop a running answer |

**Air-quality freshness** (`freshness` field): `live` = fetched from the provider during this request; `cached` = served from the local cache fetched less than 10 minutes ago; `stale` = the provider failed and an older last-good response is shown; `unavailable` = no usable data. Responses also include `fetched_at` (when the provider was queried), `cache_age_seconds` (null if the cache is dated in the future), `last_updated` (model time of the latest value, Asia/Kolkata), `has_modelled_values`, `averages_24h` with its window and `span_hours`, `data_quality` counters and `provider_status`. Naive timestamps are Asia/Kolkata (UTC+05:30). The backend always fetches 168 past hours so every endpoint shares one complete cache; after a provider failure it waits 60 seconds before querying again (requests in between get the last good data with the failure reason). A response without a single complete PM2.5/PM10 hour never replaces the last good cache. The legacy date-range endpoint returns every hour of the requested range.


---

## 🧪 Testing

```powershell
# Backend: pytest (mocked Open-Meteo and Gemini; real MCP client) — no internet needed
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest

# Frontend unit and component tests (Vitest + Testing Library), lint and build
cd frontend
npm run test
npm run lint
npm run build

# End-to-end and accessibility (Playwright + axe-core)
# Starts the backend and Vite automatically if they are not already running.
npm run test:e2e
```

Playwright uses the locally installed Google Chrome (`channel: "chrome"`). To use Playwright's bundled Chromium instead, run `npx playwright install chromium` and set `PLAYWRIGHT_CHANNEL=chromium`. The E2E suite writes review screenshots to `review-screenshots/` (git-ignored).

### Latest results (4 Dec 2026)

| Suite | Result |
|---|---|
| Backend pytest (decision engine API, air-quality cache, air-quality model API, Copilot agent with scripted Gemini responses, MCP server) | **149 passed**, 4 skipped (the model-pipeline tests need scikit-learn and SciPy, which the API environment does not install) |
| Frontend Vitest (components, Copilot panel, safe Markdown, priority and scenario maths, air-quality helpers, CSV, hooks) | **141 passed** |
| ESLint · production build | 0 problems · succeeded |
| Playwright (workflow smoke 11, incl. the seven Air Quality sections; Copilot 5; axe WCAG A/AA 3) | **19 passed**, 0 accessibility violations in light and dark themes |

Copilot tests never call Gemini: the backend suite replays scripted Gemini responses (real `google-genai` response objects) through the tool loop, and the browser suite (`e2e/copilot.spec.js`) mocks only the Copilot endpoints while the real backend serves all data. MCP tests use the official MCP client, both in-process and by launching `backend/mcp_server.py` as a stdio subprocess. A live Gemini check is a manual step: ask a question in the panel, or use **Settings → AI Copilot → Check connection**.

The backend suite checks that the API serves the saved engine outputs exactly (AHP weights, zone order Z03 · Z05 · Z02 · Z04 · Z01, cell priorities equal to the weighted criteria) and that the air-quality responses carry no priority; `test_air_api.py` checks the `/api/air/*` figures against the saved results. Run the model pipeline tests with `pip install -r requirements-ml.txt` (or in the Colab notebook).

---

## ⚠️ Limitations

> [!IMPORTANT]
> GreenPulse AI is decision support. Its outputs indicate where to look first; they are not ground truth.

- NDVI thresholds (green-cover share) are **project-calibrated**, not universal ecological classes.
- **Dynamic World** is a supporting ~10 m indicator, not building-level ground truth.
- Satellite data have **finite spatial resolution**; small features mix within pixels and 50 m cells.
- **Sentinel-2** (seasonal Oct–Dec) and **Landsat** (annual) are different sensors and are shown separately, never merged.
- **PM values are regional modelled estimates** near one coordinate, not campus or zone measurements, and do not affect the priority.
- **AHP weights** are expert judgements; the robustness checks show how much the ranking depends on them (the overall order is stable, exact top-40 membership less so).
- **Cooling** is an association measured from 12 summers of satellite data (Landsat thermal is 100 m native), not a controlled experiment; benefits assume trees reach about 25 m² canopy.
- **Planting plans and plantable potential are not verified planting sites**; any intervention needs ground review.
- The land-cover classifier was trained on points one person labelled from imagery.
- **No causal link** between campus vegetation change and air quality is claimed.
- **Air-quality models** describe regional air at reference monitors, not the campus. The fire share is the model's attribution, not proof that fires caused a given day's PM2.5; fire features add little day-to-day accuracy over weather and season. MODIS misses small and cloud-covered fires, so the fire share is likely a lower bound. Nine burning seasons give trend tests little power.
- The **next-day warning** is the model's output for the latest day in the dataset, tested with observed next-day weather; it is not a live forecast.
- **PM2.5 removed by trees** is a dry-deposition estimate with a wide range, not a measurement.
- The **AI Copilot** is a language model: it can still phrase things imperfectly. Its figures come from tools and are checked, but its interpretation is not reviewed; rely on the dashboard views for decisions. It needs internet access and a Gemini key, depends on Google's availability and quota, and its API is unauthenticated, so do not expose the backend publicly without adding authentication.
- The **MCP server** runs locally over stdio with the permissions of the user who starts it; it is read-only but has no authentication of its own.

---

## 🧰 Troubleshooting

| Symptom | Fix |
|---|---|
| `TypeError: unsupported operand type(s) for \|` when starting the backend | You are on Python 3.9. Create the venv with Python 3.10+ (`py -3.12 -m venv .venv`). |
| Dashboard shows "Could not reach the GreenPulse API" | Start the backend on port 8000, or set `VITE_API_BASE_URL`. |
| Browser console shows a CORS error | Serve the frontend from an allowed origin or add it to `GREENPULSE_CORS_ORIGINS`. |
| Air quality shows "Stale" or "Unavailable" | Open-Meteo is unreachable; the last good data is shown. Use Refresh when the network returns. The priority is unaffected. |
| "Decision-engine results not found" | `backend/data/ml/` is missing the saved outputs. Run `python -m ml run` in `backend/` (needs the model requirements) or restore the folder from git. |
| Map area is grey | OpenStreetMap tiles need internet access; the GeoJSON layers still render. |
| Copilot says "Your Gemini API configuration needs attention" | Add `GEMINI_API_KEY` to `backend/.env` (or fix the key or model name). Settings → AI Copilot shows the exact state. |
| Copilot says "Gemini is temporarily unavailable" or "took too long" | Google returned 503 (high demand) or 504, or the model did not answer within `AI_TIMEOUT_SECONDS`. Try again later, or set a `GEMINI_FALLBACK_MODEL`. |
| Copilot says the quota is used up (HTTP 429) | The error shows Google's quota detail, e.g. "Daily free-tier request limit of 20 for … reached". Quotas are per project and per model: wait for the reset (daily limits reset at midnight Pacific time), use a key from a project with a higher tier, or configure a fallback model. The backend pauses a model after a 429 (up to an hour, or Google's retry delay) instead of calling it again. |
| No Copilot button | It is switched off in Settings, or `AI_ASSISTANT_ENABLED=false` on the server. |
| MCP client shows no tools or "server disconnected" | Use absolute paths to the backend virtual-environment Python and `backend/mcp_server.py`; run it once in a terminal to see errors (it waits silently for a client on stdin when healthy). |
| `npm run test:e2e` cannot find Chrome | Install Chrome, or run `npx playwright install chromium` and set `PLAYWRIGHT_CHANNEL=chromium`. |
| Backend keeps serving old code, or exits, after a file change with `--reload` | On Windows, uvicorn's reloader restarts its worker with a console Ctrl+C event. In this project's testing that was unreliable when the server was started as a detached/background process (a minimal FastAPI app behaved the same). Behaviour can differ between terminals; if reload misbehaves, run without `--reload` and restart the server after edits. Check which process owns the port with `Get-NetTCPConnection -LocalPort 8000` before assuming the code is current. |
| `http://127.0.0.1:5173` refuses connections after `npm run dev -- --host …` in PowerShell | When npm runs through its PowerShell shim, the `--` can be consumed, so Vite never sees the flags. Use plain `npm run dev` (host and port are set in `vite.config.js`), or `npx vite --port 5174` to change the port. |
| Port 5173 or 8000 is busy | Stop the other process, or run `npx vite --port 5174` / uvicorn with `--port 8001` (then update `VITE_API_BASE_URL` and `GREENPULSE_CORS_ORIGINS`). |

---

## 🗺️ Roadmap

- [x] CSV-first FastAPI backend
- [x] Validated model pipeline (trends, clusters, anomalies, forecast, land cover, heat island) and AHP decision engine at 50 m
- [x] Planting optimiser with tree budgets
- [x] Spatial explorer with 50 m grid (447 cells) and engine, model and indicator layers
- [x] Modelled PM context with honest freshness and last-good caching
- [x] Zone comparison, Scenario Lab (sensitivity analysis), rule-based Guided Insights, exports
- [x] Light/dark/system themes, accessibility checks, automated tests
- [x] Grounded Gemini AI Copilot with read-only tools, source references and model fallback
- [x] MCP server over the same tool registry
- [x] Air-quality intelligence: fire and weather drivers of PM2.5, next-day warning, tree removal estimate, fire trend (B1–B4)
- [ ] Local PM sensor validation (ESP32 PM2.5 / PM10 node)
- [ ] Field, drone and phone-image validation workflows
- [ ] Mentor-reviewed AHP judgements
- [ ] Plant-species recommendation
- [ ] PostGIS storage and GeoTIFF tile rendering
- [ ] Authenticated production deployment

---

## 👥 Project & attribution

- **Capstone project**, Thapar Institute of Engineering & Technology (TIET), Patiala, Punjab, India.
- **Original MVP** (Earth Engine exports, CSV-first FastAPI backend, first dashboard): [@Gupta2708](https://github.com/Gupta2708). Its commits are preserved in this repository's history.
- **Premium dashboard upgrade, Gemini AI Copilot and MCP server:** Vijayshree Vaibhav ([@vijayshreepathak](https://github.com/vijayshreepathak)).
- **Data and services:** Google Earth Engine with Copernicus Sentinel-2, USGS/NASA Landsat and Google Dynamic World; Open-Meteo Air Quality API (CAMS); OpenAQ; map tiles © OpenStreetMap contributors; Google Gemini API.

<p align="center">
  Built for a greener Thapar campus 🌍
</p>
