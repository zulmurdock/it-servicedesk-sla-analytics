import os
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

load_dotenv()

url_object = URL.create(
    drivername="mysql+pymysql",
    username=os.getenv("DB_USER", "yourusername"),
    password=os.getenv("DB_PASSWORD", "yourpassword"),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "3306")),
    database="itsm_sla_dw",
    query={"charset": "utf8mb4"}
)

def main():
    df_inc = pd.read_csv("data/processed/incidents_master.csv")
    df_evt = pd.read_csv("data/processed/incident_events.csv")

    engine = create_engine(url_object)

    with engine.begin() as conn:
        # 1. Populate Dim_Category
        cats = df_inc[["category", "subcategory", "symptom"]].drop_duplicates()
        for _, r in cats.iterrows():
            conn.execute(
                text("INSERT IGNORE INTO Dim_Category (category, subcategory, symptom) VALUES (:c, :sc, :sy)"),
                {"c": r["category"], "sc": r["subcategory"], "sy": r["symptom"]}
            )

        # 2. Populate Dim_SupportGroup
        for grp in df_inc["assignment_group"].unique():
            conn.execute(
                text("INSERT IGNORE INTO Dim_SupportGroup (assignment_group) VALUES (:g)"),
                {"g": grp}
            )

        # 3. Populate Dim_Location
        for loc in df_inc["location"].unique():
            conn.execute(
                text("INSERT IGNORE INTO Dim_Location (location_name) VALUES (:l)"),
                {"l": loc}
            )

        # 4. Populate Dim_Date
        dates = pd.to_datetime(df_inc["opened_date"].dropna().unique())
        for dt in dates:
            conn.execute(
                text("""
                    INSERT IGNORE INTO Dim_Date (date_key, year_num, month_num, month_name, week_of_year, day_name, is_weekend)
                    VALUES (:dk, :yn, :mn, :mname, :wy, :dn, :iw)
                """),
                {
                    "dk": dt.strftime("%Y-%m-%d"),
                    "yn": int(dt.year),
                    "mn": int(dt.month),
                    "mname": dt.strftime("%B"),
                    "wy": int(dt.strftime("%U")),
                    "dn": dt.strftime("%A"),
                    "iw": 1 if dt.weekday() >= 5 else 0
                }
            )

        # Build lookup maps
        cat_rows = conn.execute(text("SELECT category, subcategory, symptom, category_id FROM Dim_Category")).fetchall()
        cat_map = {(r[0], r[1], r[2]): r[3] for r in cat_rows}
        grp_map = dict(conn.execute(text("SELECT assignment_group, group_id FROM Dim_SupportGroup")).fetchall())
        loc_map = dict(conn.execute(text("SELECT location_name, location_id FROM Dim_Location")).fetchall())

        # Map foreign keys onto Fact_Incidents
        df_inc["category_id"] = df_inc.apply(lambda r: cat_map[(r["category"], r["subcategory"], r["symptom"])], axis=1)
        df_inc["group_id"] = df_inc["assignment_group"].map(grp_map)
        df_inc["location_id"] = df_inc["location"].map(loc_map)

        fact_cols = [
            "incident_id", "incident_state", "opened_at", "opened_date", "opened_hour",
            "resolved_at", "closed_at", "category_id", "group_id", "location_id",
            "priority", "contact_type", "resolved_by", "closed_code",
            "reassignment_count", "reopen_count", "sys_mod_count",
            "made_sla", "knowledge", "is_fcr", "is_reopened", "mttr_hrs"
        ]

        # Clear existing fact rows for clean idempotent reload
        conn.execute(text("DELETE FROM Fact_IncidentEvents"))
        conn.execute(text("DELETE FROM Fact_Incidents"))

    print("Bulk loading 24,918 Fact_Incidents rows...")
    df_inc[fact_cols].to_sql("Fact_Incidents", con=engine, if_exists="append", index=False, method="multi", chunksize=2000)

    print("Bulk loading 141,712 Fact_IncidentEvents rows...")
    df_evt.to_sql("Fact_IncidentEvents", con=engine, if_exists="append", index=False, method="multi", chunksize=2500)

    print("Successfully loaded all Star Schema tables into MySQL `itsm_sla_dw`!")

if __name__ == "__main__":
    main()