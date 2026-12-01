# IT Service Desk SLA & Incident Root-Cause Analytics

End-to-end ITSM operational analytics pipeline, MySQL Star Schema warehouse, and interactive 3-page Power BI executive suite auditing **24,918 production incidents** and **141,712 state transition events** from the UCI ServiceNow Event Log dataset. Built to diagnose SLA breach drivers, isolate multi-hop ticket reassignment bottlenecks, and simulate Tier-1 runbook deflection ROI.

---

## Executive Dashboard Showcase

### Page 1: Executive SLA & Triage Friction Overview
![Executive SLA Dashboard](assets/page1_executive_sla.png)
*Tracks enterprise SLA compliance (**63.42%**), First-Contact Resolution (**42.54%**), Ticket Reopen Rate (**1.10%**), and Median MTTR (**25.75 hrs**), illustrating the steep compliance drop across reassignment tiers (`78.4%` direct vs. `19.0%` ping-pong) and priority SLAs.*

### Page 2: Bottleneck Matrix & Root-Cause Drill-Down
![Bottleneck Matrix Dashboard](assets/page2_bottleneck_matrix.png)
*Quantifies the **46.78 percentage-point SLA penalty** caused by multi-hop handoffs (`78.39%` direct L1 SLA vs. `31.61%` ping-pong SLA across **9,115 breached tickets**), pairing an interactive Decomposition Tree with a conditional-formatted Assignment Group SLA & Friction Matrix.*

### Page 3: 24-Hour Shift Cycle & What-If Runbook Simulator
![Shift and What-If Simulator](assets/page3_shift_whatif_sim.png)
*Maps hourly intake surges against afternoon SLA breach spikes (`44%` peak at 14:00), evaluates resolution closed-code reopen rates, and provides a dynamic **What-If L1 Runbook Deflection Simulator** projecting a **+2.41 percentage-point SLA lift (`63.42%` -> `65.83%`)** at 25% ping-pong deflection.*

---

## Key Operational Insights & Findings

* **The Triage Ping-Pong Penalty (-46.78 pp):** Incidents resolved directly at Tier-1 (`0` reassignments) achieve **78.39% SLA compliance**, whereas tickets reassigned 2+ times drop to **31.61% SLA compliance** (`19.0%` for `4+` ping-pong handoffs).
* **Severe High-Priority SLA Bottlenecks:** Strict 1-4 hour SLAs on `P1 - Critical` and `P2 - High` incidents experience **98.1%** and **99.5%** breach rates due to L1/L2 escalation delays, compared to `P3 - Moderate` (**64.5% met**) and `P4 - Low` (**84.1% met**).
* **Queue-Level Variance & Unrouted Intake:** Frontline `Group 70` resolves **9,444 incidents** at **83.84% SLA compliance** (`0.50 hrs` median MTTR), while downstream queues `Group 10` (`25.07%` SLA, `402.37 hrs` MTTR) and `Unassigned` tickets (`2,157` volume, `48.63%` SLA, `1.59` avg reassignments) drive disproportionate backlog.
* **Afternoon Shift Handoff Spike:** Ticket intake surges between **08:00 and 11:00** (peaking at **3,014 incidents** at 09:00), driving downstream SLA breach rates to a peak of **44% at 14:00** and **41% at 17:00**.
* **Simulated Runbook Deflection ROI:** Deflecting **25%** of multi-hop ping-pong tickets via standardized Tier-1 knowledge base runbooks recovers ~600 breached incidents, lifting overall SLA compliance from **63.42% to 65.83%**.

---

## Architecture & Data Pipeline

```text
UCI ServiceNow Event Log (141,712 Raw State Transitions)
       │
       ▼  Python (Pandas / NumPy / SQLAlchemy / PyMySQL)
┌──────────────────────────────────────────────────────────┐
│  1. Event-Log Deduplication & Lifecycle Reconstruction   │
│     • Collapsed 141,712 state rows into 24,918 unique    │
│       incident lifecycles (`Fact_Incidents`)             │
│     • Engineered MTTR (hrs), FCR flags, triage path      │
│       tiers, and opened-hour shift buckets               │
└──────────────────────────────────────────────────────────┘
       │
       ▼  MySQL 8.0 Star Schema (`itsm_sla_dw`)
┌──────────────────────────────────────────────────────────┐
│  Fact Tables:                                            │
│    • Fact_Incidents (24,918 incident lifecycles)         │
│    • Fact_IncidentEvents (141,712 state transitions)     │
│  Dimension Tables:                                       │
│    • Dim_Category (category, subcategory, symptom)       │
│    • Dim_SupportGroup (assignment_group)                 │
│    • Dim_Location (location)                             │
│    • Dim_Date (calendar hierarchy & month sorting)       │
└──────────────────────────────────────────────────────────┘
       │
       ▼  Power BI Desktop (DAX & What-If Modeling)
┌──────────────────────────────────────────────────────────┐
│  • 14+ Custom DAX Measures (SLA %, FCR %, Reopen Rate %, │
│    Median MTTR, Ping-Pong SLA Penalty, What-If Lift)     │
│  • 3-Page Frameless Dark-Mode Executive Report           │
└──────────────────────────────────────────────────────────┘
```

---

## Technical Highlights (SQL & DAX)

### Process-Mining & Root-Cause SQL (`sql/itsm_analytics_queries.sql`)
* Authored analytical queries using **CTEs and window functions (`LAG`, `LEAD`, `PERCENT_RANK`, `DENSE_RANK`)** to reconstruct group-to-group handoff sequences, benchmark queue-level SLA compliance, and isolate extreme outlier tickets (e.g., `INC0005927` with 27 reassignments and `1,174.20 hrs` MTTR).

### Core DAX Measures (`_Measures`)
```dax
SLA Drop From Reassignment = 
[Direct Triage SLA %] - [Ping-Pong SLA %]

Projected SLA Compliance % = 
VAR PingPongTickets = CALCULATE([Total Incidents], 'fact_incidents'[reassignment_count] >= 2)
VAR RecoveredBreaches = 
    PingPongTickets * [SLA Drop From Reassignment] * 'PingPong Reduction %'[PingPong Reduction % Value]
RETURN
    DIVIDE([SLA Met Count] + RecoveredBreaches, [Total Incidents], 0)
```

---

## Repository Structure

```text
it-servicedesk-sla-analytics/
├── assets/
│   ├── page1_executive_sla.png
│   ├── page2_bottleneck_matrix.png
│   └── page3_shift_whatif_sim.png
├── data/
│   └── sample_incident_events.csv    # 100-row schema preview of raw event log
├── powerbi/
│   └── servicedesk.pbix       # 3-page Star Schema Power BI report (embedded data)
├── scripts/
│   ├── clean_itsm.py                 # Lifecycle reconstruction & feature engineering
│   └── load_itsm_db.py               # Bulk MySQL Star Schema loader
├── sql/
│   ├── schema_ddl.sql                # Star Schema DDL & foreign keys
│   └── itsm_analytics_queries.sql    # Process-mining & SLA root-cause queries
├── .gitignore
└── README.md
```

---

## How to Reproduce

1. **Download Raw Dataset:** Download `incident_event_log.csv` from the [UCI Machine Learning Repository — Incident Management Process Enriched Event Log](https://archive.ics.uci.edu/dataset/498/incident+management+process+enriched+event+log) and place it inside `data/raw/`. *(A 100-row schema preview is included in `data/sample_incident_events.csv`.)*
2. **Run Python ETL & Load MySQL:**
   ```bash
   pip install pandas numpy sqlalchemy pymysql
   python scripts/clean_itsm.py
   python scripts/load_itsm_db.py
   ```
3. **Execute Analytical SQL Queries:** Run `sql/itsm_analytics_queries.sql` in MySQL Workbench against `itsm_sla_dw`.
4. **Open Power BI Report:** Launch `powerbi/servicedesk.pbix` in Power BI Desktop (the compressed VertiPaq dataset is embedded directly in the `.pbix` file) and interact with the **Shift & What-If Sim** deflection slider on Page 3.
