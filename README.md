# Fabric Real-Time Bike Analytics

[![CI](https://img.shields.io/badge/CI-GitHub_Actions_(Pytest_%7C_Ruff)-2088FF?logo=githubactions&logoColor=white)](.github/workflows/ci.yml)
[![Microsoft Fabric](https://img.shields.io/badge/Microsoft_Fabric-Real--Time_Intelligence-117865?logo=microsoft&logoColor=white)](#architecture)
[![KQL](https://img.shields.io/badge/Query_Language-KQL-0078D4?logo=azuredataexplorer&logoColor=white)](#validation--operational-kql-queries)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An end-to-end real-time streaming analytics, observability, and alerting platform built on **Microsoft Fabric Real-Time Intelligence**, processing the **London Bike Share sample stream** with automated KQL data-quality validation and CI/CD governance.

---

## TL;DR

- **Problem:** Streaming mobility pipelines require sub-minute operational visibility, strict aggregation grain guarantees, and noise-free alerting without overwhelming downstream recipients.
- **Solution:** Built a dual-path streaming pipeline in Microsoft Fabric (`Eventstream` → `Eventhouse / KQL` → `Real-Time Dashboard` & `Activator`) using the London Bike Share sample stream, governed by automated CI checks (`Pytest`, `Ruff` via GitHub Actions) and `Dev → Test` ALM promotion via Fabric Deployment Pipelines.
- **Result:** Validated continuous ingestion at ~1s max watermark delay across **8.59M+ raw events** and **19 London neighbourhoods** with **0 duplicate grain keys**, **0 schema/range violations**, a threshold-crossing Teams alert rule configured (`Decreases below 50`), and automated CI/CD regression checks.

---

## Architecture

```text
London Bike Share Sample Stream
                |
                v
      BikeAnalyticsEventstream
                |
        +-------+------------------------------+
        |                                      |
        v                                      v
BikeAnalyticsDestination       GroupBikeAvailabilityByNeighbourhood
        |                       (1-min Tumbling Window, SUM(No_Bikes))
        v                                      |
  BikeShareRaw                                 v
        |                         BikeAvailabilityDestination
        |                                      |
        +------------------+-------------------+
                           |
                           v
                   BikeAnalyticsKQL
                           |
        +------------------+-------------------+
        |                                      |
        v                                      v
BikeAnalyticsDashboard           BikeAvailabilityActivator
                                               |
                                               v
                                     Microsoft Teams action
```

### Fabric Components

| Layer / Role | Fabric Item | Purpose |
|---|---|---|
| Storage & Compute | `BikeAnalyticsEventhouse` / `BikeAnalyticsKQL` | Hosts raw and minute-aggregated KQL tables |
| Ingestion & Stream Processing | `BikeAnalyticsEventstream` (`BikeShareSource`) | Parallel raw ingestion and 1-minute tumbling aggregations |
| Raw Table | `BikeShareRaw` | Immutable event history across 120 bike points |
| Aggregated Table | `BikeAvailabilityMinute` | Deterministic `(Neighbourhood, Window_End_Time)` grain |
| Analytics & Validation | `BikeAnalyticsKQL_queryset` | Operational snapshots, grain checks, and gap detection |
| Visualization | `BikeAnalyticsDashboard` | Live KPIs, neighbourhood rankings, and time-filtered trends |
| Alerting | `BikeAvailabilityActivator` | State-transition threshold alerting to Microsoft Teams |

### Workspace & Dashboard Previews

![Microsoft Fabric workspace with synchronized real-time analytics artifacts](workspace-overview.png)
![Microsoft Fabric Real-Time Dashboard for London Bike Share availability](real-time-dashboard.png)

---

## Key Engineering Decisions

| Decision | Rationale & Rejected Alternatives |
|---|---|
| **Dual-path Eventstream (Raw + Aggregated)** | Decouples immutable event replay and latest-point snapshots (`BikeShareRaw`) from low-latency trend charts and alerting (`BikeAvailabilityMinute`). *Rejected:* single raw table with query-time aggregation, which increases dashboard and alert compute latency across 8.5M+ rows. |
| **1-minute Tumbling Window (`0s` offset, `Window_End_Time`)** | Enforces non-overlapping, deterministic `(Neighbourhood, Window_End_Time)` grain with ~1s watermark lag. *Rejected:* hopping or sliding windows, which complicate grain deduplication and amplify storage for minute-level KPIs. |
| **Edge-triggered alert (`Decreases below 50`)** | Detects state transitions (`>= 50 → < 50`) rather than persistent states, preventing alert storms and Fabric Activator throttling. *Rejected:* persistent level trigger (`Is less than 50`), which previously caused excessive activations and temporary recipient throttling. |
| **No synthetic backfilling for missing windows** | Preserves auditability and data truthfulness in append-only telemetry (`2026-11-08 02:47–02:49 UTC`). *Rejected:* synthetic interpolation or forward-filling, which would mask real platform/stream continuity incidents. |
| **Real-Time Dashboard over Power BI App** | Supports native sub-minute live refresh, `_startTime`/`_endTime` KQL parameter binding, and `arg_max()` snapshots directly on KQL tables. *Rejected:* a separate Power BI report/workspace app, which would duplicate analytical logic. |
| **CI validation (`Pytest` + `Ruff`) before Fabric promotion** | Validates KQL query contracts and Python hygiene on every GitHub push prior to `Dev → Test` Deployment Pipeline promotion. *Rejected:* manual-only validation inside the Fabric UI after deployment. |

---

## Data Model & Streaming Transformation

- **Raw Path (`BikeShareRaw`):** Preserves incoming JSON payloads from the sample stream without transformation. Repeated `BikepointID` values represent historical observations over time (not a unique table key).
- **Aggregated Path (`BikeAvailabilityMinute`):** Produced by `GroupBikeAvailabilityByNeighbourhood` (`SUM(No_Bikes)` grouped by `Neighbourhood`, `1-minute` tumbling window, `0s` offset, timestamped on `Window_End_Time`).
  - **Logical Key / Grain:** `(Neighbourhood, Window_End_Time)` — strictly 1 row per neighbourhood per completed minute.
- **Runtime Telemetry (Observed):** Active ingestion with **0 backlogged events**, **0 runtime/deserialization/conversion errors**, and **~1s max watermark delay**.

---

## Data Quality & Stream-Continuity Audit

> **Snapshot Note:** Audit queries below were executed sequentially on **November 11, 2026** while `BikeAnalyticsEventstream` remained live. Because new minute windows continuously arrive during execution, row and window totals differ slightly across sequential query snapshots (e.g., `+19` rows between consecutive minute-table queries reflects `1` newly completed minute across `19` neighbourhoods).

### Validated Quality & Grain Metrics (Sequential Snapshots)

| Scope | Metric | Validated Result |
|---|---|---:|
| **`BikeShareRaw`** | Raw rows observed (snapshot 1) | 8,595,090 |
| **`BikeShareRaw`** | Distinct bike points / streets / neighbourhoods | 120 / 120 / 19 |
| **`BikeShareRaw`** | Nulls, empty IDs, invalid lat/lon, negative bike/dock counts | **0** |
| **`BikeShareRaw`** | Bike count range / Empty-dock range | `0–46` / `0–42` |
| **`BikeAvailabilityMinute`** | Aggregated rows / Distinct minute windows (earlier snapshot) | 270,567 / 14,037 |
| **`BikeAvailabilityMinute`** | Null neighbourhoods, null/negative `TotalBikes`, null timestamps | **0** |
| **`BikeAvailabilityMinute`** | `TotalBikes` range across neighbourhoods | `16–1,005` |
| **Grain Check** | Total keys vs. unique `(Neighbourhood, Window_End_Time)` keys (later snapshot) | 270,586 / 270,586 (**0 duplicates, 0 conflicts**) |

### Stream-Continuity Incident

Across the audited timeline snapshot (**14,245 expected minute windows**):

```text
14,245 expected = 14,242 complete (19/19 neighbourhoods) + 1 partial (7/19) + 2 missing (0 rows)
(14,243 total observed windows persisted in BikeAvailabilityMinute)
```

| Window End Time (UTC) | Status | Detail |
|---|---|---|
| `2026-11-08 02:46` | Complete | 19 / 19 neighbourhoods |
| `2026-11-08 02:47` | Partial | 7 / 19 neighbourhoods |
| `2026-11-08 02:48–02:49` | Missing | 0 rows (2-minute gap) |
| `2026-11-08 02:50` | Complete | 19 / 19 neighbourhoods |

Root cause could not be determined from retained telemetry and is intentionally documented without unverified attribution or synthetic backfill.

### Validation & Operational KQL Queries

<details>
<summary><strong>1. Raw Data Quality Validation (<code>BikeShareRaw</code>)</strong></summary>

```kusto
BikeShareRaw
| summarize
    TotalRows = count(),
    DistinctBikepoints = dcount(BikepointID),
    DistinctStreets = dcount(Street),
    DistinctNeighbourhoods = dcount(Neighbourhood),
    MissingBikepointIDs = countif(isempty(BikepointID)),
    MissingStreets = countif(isempty(Street)),
    MissingNeighbourhoods = countif(isempty(Neighbourhood)),
    MissingLatitudes = countif(isnull(Latitude)),
    MissingLongitudes = countif(isnull(Longitude)),
    InvalidLatitudes = countif(Latitude < -90 or Latitude > 90),
    InvalidLongitudes = countif(Longitude < -180 or Longitude > 180),
    MissingBikeCounts = countif(isnull(No_Bikes)),
    NegativeBikeCounts = countif(No_Bikes < 0),
    MinimumBikeCount = min(No_Bikes),
    MaximumBikeCount = max(No_Bikes),
    MissingEmptyDockCounts = countif(isnull(No_Empty_Docks)),
    NegativeEmptyDockCounts = countif(No_Empty_Docks < 0),
    MinimumEmptyDockCount = min(No_Empty_Docks),
    MaximumEmptyDockCount = max(No_Empty_Docks),
    LatestIngestionTime = max(ingestion_time())
```
</details>

<details>
<summary><strong>2. Minute Aggregation Validation (<code>BikeAvailabilityMinute</code>)</strong></summary>

```kusto
BikeAvailabilityMinute
| summarize
    TotalRows = count(),
    DistinctNeighbourhoods = dcount(Neighbourhood),
    DistinctTimeWindows = dcount(Window_End_Time),
    MissingNeighbourhoods = countif(isempty(Neighbourhood)),
    MissingTotalBikes = countif(isnull(TotalBikes)),
    NegativeTotalBikes = countif(TotalBikes < 0),
    MinimumTotalBikes = min(TotalBikes),
    MaximumTotalBikes = max(TotalBikes),
    MissingWindowEndTimes = countif(isnull(Window_End_Time)),
    FirstWindowEndTime = min(Window_End_Time),
    LatestWindowEndTime = max(Window_End_Time),
    LatestIngestionTime = max(ingestion_time())
```
</details>

<details>
<summary><strong>3. Grain & Duplicate-Key Validation</strong></summary>

```kusto
BikeAvailabilityMinute
| summarize
    RecordsPerKey = count(),
    MinimumTotalBikes = min(TotalBikes),
    MaximumTotalBikes = max(TotalBikes),
    DistinctTotalBikeValues = dcount(TotalBikes),
    FirstIngestionTime = min(ingestion_time()),
    LatestIngestionTime = max(ingestion_time())
    by Neighbourhood, Window_End_Time
| summarize
    TotalGrainKeys = count(),
    UniqueGrainKeys = countif(RecordsPerKey == 1),
    DuplicatedGrainKeys = countif(RecordsPerKey > 1),
    RowsInDuplicatedKeys = sumif(RecordsPerKey, RecordsPerKey > 1),
    MaximumRecordsPerKey = max(RecordsPerKey),
    KeysWithConflictingValues = countif(RecordsPerKey > 1 and DistinctTotalBikeValues > 1)
```
</details>

<details>
<summary><strong>4. Window-Completeness & Gap Detection</strong></summary>

```kusto
// Completeness summary
BikeAvailabilityMinute
| summarize NeighbourhoodsPerWindow = dcount(Neighbourhood), RowsPerWindow = count() by Window_End_Time
| summarize
    TotalWindows = count(),
    CompleteWindows = countif(NeighbourhoodsPerWindow == 19 and RowsPerWindow == 19),
    IncompleteWindows = countif(NeighbourhoodsPerWindow != 19 or RowsPerWindow != 19),
    MinimumNeighbourhoodsPerWindow = min(NeighbourhoodsPerWindow),
    MaximumNeighbourhoodsPerWindow = max(NeighbourhoodsPerWindow)
```

```kusto
// Gap detection
BikeAvailabilityMinute
| summarize
    RowsPerWindow = count(),
    NeighbourhoodsPerWindow = dcount(Neighbourhood),
    FirstIngestionTime = min(ingestion_time()),
    LatestIngestionTime = max(ingestion_time())
    by Window_End_Time
| order by Window_End_Time asc
| serialize
| extend PreviousWindowEndTime = prev(Window_End_Time)
| extend GapMinutes = datetime_diff("minute", Window_End_Time, PreviousWindowEndTime)
| where GapMinutes > 1 or RowsPerWindow != 19 or NeighbourhoodsPerWindow != 19
| project
    PreviousWindowEndTime,
    Window_End_Time,
    GapMinutes,
    MissingWindowCount = iff(isnull(PreviousWindowEndTime), long(null), GapMinutes - 1),
    RowsPerWindow,
    NeighbourhoodsPerWindow,
    FirstIngestionTime,
    LatestIngestionTime
| order by Window_End_Time asc
```
</details>

<details>
<summary><strong>5. Operational Snapshot & Time-Filtered Trend (Dashboard Queries)</strong></summary>

```kusto
// Latest operational snapshot per neighbourhood
BikeShareRaw
| summarize arg_max(ingestion_time(), *) by BikepointID
| summarize
    TotalBikes = sum(No_Bikes),
    TotalEmptyDocks = sum(No_Empty_Docks),
    BikePoints = dcount(BikepointID)
    by Neighbourhood
| extend TotalDocks = TotalBikes + TotalEmptyDocks
| extend AvailabilityPercent = round(100.0 * TotalBikes / TotalDocks, 1)
| order by TotalBikes desc
```

```kusto
// Dashboard trend bound to _startTime and _endTime
BikeAvailabilityMinute
| where Window_End_Time between (_startTime .. _endTime)
| summarize TotalAvailableBikes = sum(TotalBikes) by Window_End_Time
| order by Window_End_Time asc
| render timechart
```
</details>

---

## Real-Time Dashboard & Alerting

- **`BikeAnalyticsDashboard`:** Live-refreshing operational view (`Last 1 hour` default window) with 5 visuals: `Total Available Bikes`, `Empty Docks`, `Top 10 Neighbourhoods by Available Bikes`, `Bike Availability by Neighbourhood`, and `Total Bike Availability Trend` (bound to `_startTime` / `_endTime`).
- **`BikeAvailabilityActivator` (`Low Bike Availability Alert`):**
  - **Configured Rule:** `Neighbourhood` → `TotalBikes` **`Decreases below`** `50` (`Every time the condition is met`).
  - **Action:** Microsoft Teams message (`Low bike availability detected`) enriched with `Neighbourhood` and `TotalBikes`.
  - **Operational Observation:** Switching from `Is less than 50` to `Decreases below 50` stopped repeated 5-minute activation storms while keeping the rule `Running` and recording natural threshold crossings. Post-fix Teams delivery to the recipient was not independently confirmed during the observation window.

---

## CI/CD and ALM

The project enforces automated code/query quality gates and structured workspace promotion:

1. **Continuous Integration (GitHub Actions — `.github/workflows/ci.yml`):**
   - Triggers automatically on every `push` / pull request targeting `main`.
   - Installs pinned dev dependencies from `requirements-dev.txt`.
   - Runs **`Ruff`** (configured in `pyproject.toml`) for linting and formatting compliance.
   - Runs **`Pytest`** (`tests/test_kql_queries.py`) to validate KQL query structure, invariants, and repository integrity before merge.
2. **Source Control & ALM (`Dev → Test`):**
   - The `Dev` workspace is connected to GitHub (`main`) via native **Fabric Git integration** (`BikeAnalyticsEventhouse`, `BikeAnalyticsEventstream`, `BikeAnalyticsDashboard`, `BikeAvailabilityActivator`).
   - **Fabric Deployment Pipelines** promote validated artifacts cleanly from **`Dev` → `Test`**.

### Post-Deployment Manual Steps

Because Microsoft Fabric does not declaratively deploy streaming runtime states, environment-bound connections, or runtime Activator condition edits via Git/Deployment Pipelines, complete these steps after every `Dev → Test` promotion:

1. **Verify Connections & Destinations:** Open `BikeAnalyticsEventstream` in the target workspace and confirm `BikeAnalyticsDestination` (`BikeShareRaw`) and `BikeAvailabilityDestination` (`BikeAvailabilityMinute`) point to the target `BikeAnalyticsKQL` database.
2. **Activate Eventstream:** Manually start/activate `BikeAnalyticsEventstream` to begin sample-stream ingestion and aggregation.
3. **Configure/Verify Activator Runtime Rule:** Open `BikeAvailabilityActivator` and explicitly verify/set the runtime rule (Git sync does not surface runtime condition changes as pending diffs):
   - **Attribute:** `TotalBikes` | **Condition:** `Decreases below` | **Value:** `50` | **Occurrence:** `Every time the condition is met`
   - **Action:** Microsoft Teams message (confirm target recipient permissions and avoid repeated test triggers to prevent throttling).
4. **Run Smoke Validation:** Execute the raw and grain-validation queries in `BikeAnalyticsKQL` to confirm active ingestion and `0` duplicate keys.

---

## Known Limitations

- **No full IaC for streaming runtime state:** Eventstream activation, target environment bindings, and Activator runtime rule edits (`Decreases below 50`) are not fully declarative in Git and require manual post-deployment steps.
- **Historical continuity gap:** The retained dataset contains 1 partial window and 2 missing windows (`2026-11-08 02:47–02:49 UTC`) with no automated backfill implemented.
- **Teams alerting & throttling:** Delivery relies on recipient availability and Fabric Activator throttling policies; delivery of a new Teams message after the rule fix was not independently confirmed during the observation window.
- **Continuous metric growth:** Row and window counts increase continuously while Eventstream remains active.
- **Excluded secrets:** Connection credentials, tokens, and Teams recipients are intentionally kept out of source control.

---

## Repository Structure

```text
.
├── .github/
│   └── workflows/
│       └── ci.yml
├── BikeAnalyticsDashboard.KQLDashboard/
├── BikeAnalyticsEventhouse.Eventhouse/
├── BikeAnalyticsEventstream.Eventstream/
├── BikeAvailabilityActivator.Reflex/
├── tests/
│   └── test_kql_queries.py
├── LICENSE
├── README.md
├── pyproject.toml
├── real-time-dashboard.png
├── requirements-dev.txt
└── workspace-overview.png
```

---

## Quickstart / Reproduction

- **Prerequisites:** Microsoft Fabric capacity/Trial with Real-Time Intelligence enabled, GitHub repo access, and Teams action permissions.
- **Local CI Validation:**
  ```bash
  pip install -r requirements-dev.txt
  ruff check .
  pytest
  ```
- **Fabric Deployment:** Create a workspace → connect via Fabric Git integration (`main`) → verify `BikeAnalyticsEventhouse` (`BikeShareRaw`, `BikeAvailabilityMinute`) → follow the [Post-Deployment Manual Steps](#post-deployment-manual-steps).

---

## Tech Stack & Skills Demonstrated

- **Streaming & Storage:** Microsoft Fabric Real-Time Intelligence, Real-Time Hub, Eventstream (no-code tumbling windows), Eventhouse, KQL Database, Kusto Query Language (KQL).
- **Observability & Alerting:** Real-Time Dashboard (`_startTime`/`_endTime` parameters, `arg_max()` snapshots), Data Activator state-transition rules, Microsoft Teams integration, stream continuity & grain auditing.
- **CI/CD & Engineering Governance:** GitHub Actions, Pytest, Ruff (`pyproject.toml`), Fabric Git integration, Fabric Deployment Pipelines (`Dev → Test`).

---

## License

This project is licensed under the terms of the [MIT License](LICENSE).
