import os
import numpy as np
import pandas as pd

RAW_PATH = "data/raw/incident_event_log.csv"
OUT_DIR = "data/processed"

def parse_uci_datetime(series: pd.Series) -> pd.Series:
    cleaned = series.replace("?", np.nan)
    return pd.to_datetime(cleaned, dayfirst=True, errors="coerce")

def main():
    if not os.path.exists(RAW_PATH):
        raise FileNotFoundError(f"Place incident_event_log.csv at {RAW_PATH}")

    print("Loading UCI ServiceNow Incident Event Log...")
    df = pd.read_csv(RAW_PATH, dtype=str)
    print(f"Raw event rows loaded: {len(df):,}")

    # 1. Replace literal '?' with proper NaN
    df.replace("?", np.nan, inplace=True)

    # 2. Parse timestamps
    date_cols = ["opened_at", "sys_created_at", "sys_updated_at", "resolved_at", "closed_at"]
    for col in date_cols:
        if col in df.columns:
            df[col] = parse_uci_datetime(df[col])

    # 3. Numeric & Boolean conversions
    df["sys_mod_count"] = pd.to_numeric(df["sys_mod_count"], errors="coerce").fillna(0).astype(int)
    df["reassignment_count"] = pd.to_numeric(df["reassignment_count"], errors="coerce").fillna(0).astype(int)
    df["reopen_count"] = pd.to_numeric(df["reopen_count"], errors="coerce").fillna(0).astype(int)
    df["made_sla"] = df["made_sla"].map({"true": 1, "True": 1, "TRUE": 1, "false": 0, "False": 0, "FALSE": 0}).fillna(0).astype(int)
    df["knowledge"] = df["knowledge"].map({"true": 1, "True": 1, "false": 0, "False": 0}).fillna(0).astype(int)

    # Clean priority label (e.g., "3 - Moderate" -> "P3 - Moderate")
    df["priority_clean"] = df["priority"].fillna("Unknown").apply(
        lambda x: f"P{x}" if x[0].isdigit() else x
    )

    # Fill missing categorical attributes cleanly
# Fill missing categorical attributes cleanly
    for cat_col, default_val in [
        ("category", "Uncategorized"),
        ("subcategory", "General"),
        ("symptom", "Not Specified"),
        ("assignment_group", "Unassigned"),
        ("resolved_by", "System / Unassigned"),
        ("closed_code", "Not Specified"),
        ("contact_type", "Unknown"),
        ("location", "Unknown")
    ]:
        if cat_col in df.columns:
            df[cat_col] = df[cat_col].fillna(default_val)
        else:
            df[cat_col] = default_val
    # 4. Sort chronologically per incident to build Event Audit Log & Incident Master
    df.sort_values(by=["number", "sys_mod_count", "sys_updated_at"], inplace=True)

    # Save Event-Level Table (for SQL LAG/LEAD state transition analysis)
    event_cols = [
        "number", "sys_mod_count", "incident_state", "sys_updated_at",
        "assignment_group", "priority_clean", "reassignment_count", "reopen_count"
    ]
    df_events = df[event_cols].copy()
    df_events.rename(columns={"number": "incident_id", "priority_clean": "priority"}, inplace=True)

    # 5. Collapse to 1 row per unique incident (latest state snapshot)
    df_master = df.groupby("number", as_index=False).last()

    # Calculate MTTR (Resolution Hours)
    df_master["end_timestamp"] = df_master["resolved_at"].fillna(df_master["closed_at"]).fillna(df_master["sys_updated_at"])
    df_master["mttr_hrs"] = ((df_master["end_timestamp"] - df_master["opened_at"]).dt.total_seconds() / 3600.0).round(2)
    df_master.loc[df_master["mttr_hrs"] < 0, "mttr_hrs"] = np.nan

    # Operational Flags
    df_master["is_fcr"] = np.where(
        (df_master["reassignment_count"] == 0) & (df_master["reopen_count"] == 0) & (df_master["made_sla"] == 1),
        1, 0
    )
    df_master["is_reopened"] = np.where(df_master["reopen_count"] > 0, 1, 0)
    df_master["opened_hour"] = df_master["opened_at"].dt.hour
    df_master["opened_date"] = df_master["opened_at"].dt.strftime("%Y-%m-%d")

    master_cols = [
        "number", "incident_state", "opened_at", "opened_date", "opened_hour",
        "resolved_at", "closed_at", "category", "subcategory", "symptom",
        "priority_clean", "contact_type", "location", "assignment_group",
        "resolved_by", "closed_code", "reassignment_count", "reopen_count",
        "sys_mod_count", "made_sla", "knowledge", "is_fcr", "is_reopened", "mttr_hrs"
    ]
    df_incidents = df_master[master_cols].copy()
    df_incidents.rename(columns={"number": "incident_id", "priority_clean": "priority"}, inplace=True)

    os.makedirs(OUT_DIR, exist_ok=True)
    df_incidents.to_csv(f"{OUT_DIR}/incidents_master.csv", index=False)
    df_events.to_csv(f"{OUT_DIR}/incident_events.csv", index=False)

    print(f"\nUnique Incidents Extracted: {len(df_incidents):,}")
    print(f"Event Transition Rows Saved: {len(df_events):,}")
    print(f"Overall SLA Compliance Rate: {df_incidents['made_sla'].mean()*100:.2f}%")
    print(f"First-Contact Resolution (FCR) Rate: {df_incidents['is_fcr'].mean()*100:.2f}%")
    print(f"Median MTTR (Hours): {df_incidents['mttr_hrs'].median():.2f} hrs")
    print("\n--- Priority Breakdown ---")
    print(df_incidents["priority"].value_counts())

if __name__ == "__main__":
    main()