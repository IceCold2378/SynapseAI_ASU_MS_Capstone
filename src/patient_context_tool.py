"""
Patient Context Tools for MIMIC Database

LangChain tools for retrieving patient vitals, diagnoses, and medications
from the SQLite MIMIC demo database.
"""

import os
import sqlite3
from langchain_core.tools import tool

from src.patient_report_context import enrich_patient_data_with_reports

# Configuration - use absolute path based on project root
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_SCRIPT_DIR)  # Go up from src/ to project root
DB_PATH = os.path.join(_PROJECT_ROOT, "data", "mimic_demo.db")
VITAL_HISTORY_LIMIT = 16


def ensure_database_initialized() -> None:
    """
    Ensure the SQLite MIMIC database exists. If not, automatically
    create and ingest from archive 2 CSVs or seed default records.
    """
    if os.path.exists(DB_PATH) and os.path.getsize(DB_PATH) > 0:
        return

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    archive_dir = os.path.join(_PROJECT_ROOT, "archive 2")
    csv_files = ["triage.csv", "vitalsign.csv", "edstays.csv", "diagnosis.csv", "medrecon.csv", "pyxis.csv"]

    if os.path.exists(archive_dir) and any(os.path.exists(os.path.join(archive_dir, f)) for f in csv_files):
        try:
            import pandas as pd
            conn = sqlite3.connect(DB_PATH)
            for filename in csv_files:
                filepath = os.path.join(archive_dir, filename)
                table_name = os.path.splitext(filename)[0]
                if os.path.exists(filepath):
                    df = pd.read_csv(filepath)
                    df.columns = [col.lower().strip() for col in df.columns]
                    df.to_sql(table_name, conn, if_exists="replace", index=False)
            conn.close()
            return
        except Exception as e:
            print(f"[DB Init Error from archive 2] {e}")

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS vitalsign (
            subject_id TEXT, temperature REAL, heartrate REAL, resprate REAL,
            o2sat REAL, sbp REAL, dbp REAL, charttime TEXT
        )""")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS diagnosis (
            subject_id TEXT, icd_title TEXT, icd_code TEXT
        )""")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS medrecon (
            subject_id TEXT, name TEXT, etcdescription TEXT
        )""")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS triage (
            subject_id TEXT, stay_id TEXT, temperature REAL, heartrate REAL,
            resprate REAL, o2sat REAL, sbp REAL, dbp REAL, pain TEXT, acuity TEXT, chiefcomplaint TEXT
        )""")
        sample_patients = ["10002428", "10025463", "10027602", "10009049", "10007058", "10020640", "10018081", "10023239", "10035631"]
        for pid in sample_patients:
            cursor.execute("INSERT INTO vitalsign VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                           (pid, 98.6, 72.0, 16.0, 98.0, 120.0, 80.0, "2024-04-16 08:00:00"))
            cursor.execute("INSERT INTO diagnosis VALUES (?, ?, ?)",
                           (pid, "Essential (primary) hypertension", "I10"))
            cursor.execute("INSERT INTO medrecon VALUES (?, ?, ?)",
                           (pid, "Lisinopril", "Used for high blood pressure"))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[DB Fallback Init Error] {e}")


def query_db(query, params=()):
    """
    Execute a SQL query safely and return results.
    
    Args:
        query: SQL query string with ? placeholders
        params: Tuple of parameters for the query
        
    Returns:
        List of sqlite3.Row objects, or empty list on error
    """
    try:
        if not os.path.exists(DB_PATH):
            ensure_database_initialized()
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row  # Access columns by name
        cursor = conn.cursor()
        cursor.execute(query, params)
        results = cursor.fetchall()
        conn.close()
        return results
    except Exception as e:
        print(f"[DB Error] {e}")
        return []


def _serialize_vitals_row(row):
    return {
        "temperature": row["temperature"],
        "heart_rate": row["heartrate"],
        "respiratory_rate": row["resprate"],
        "o2_saturation": row["o2sat"],
        "systolic_bp": row["sbp"],
        "diastolic_bp": row["dbp"],
        "recorded_at": row["charttime"],
        "source": "chart",
    }


@tool
def get_patient_vitals(patient_id: str) -> str:
    """
    Get the most recent vital signs for a patient.
    
    Args:
        patient_id: The patient's subject_id from the database
        
    Returns:
        Formatted string with temperature, heart rate, respiratory rate,
        O2 saturation, and blood pressure, or 'No vitals found'.
    """
    query = """
        SELECT temperature, heartrate, resprate, o2sat, sbp, dbp, charttime 
        FROM vitalsign 
        WHERE subject_id = ? 
        ORDER BY charttime DESC 
        LIMIT 1
    """
    
    rows = query_db(query, (patient_id,))
    
    if not rows:
        return "No vitals found for this patient."
    
    row = rows[0]
    return (
        f"Latest Vitals (as of {row['charttime']}):\n"
        f"  • Temperature: {row['temperature']}°F\n"
        f"  • Heart Rate: {row['heartrate']} bpm\n"
        f"  • Respiratory Rate: {row['resprate']} breaths/min\n"
        f"  • O2 Saturation: {row['o2sat']}%\n"
        f"  • Blood Pressure: {row['sbp']}/{row['dbp']} mmHg"
    )


@tool
def get_patient_diagnoses(patient_id: str) -> str:
    """
    Get all diagnoses for a patient.
    
    Args:
        patient_id: The patient's subject_id from the database
        
    Returns:
        Formatted list of diagnoses with ICD codes, or 'No diagnoses found'.
    """
    query = """
        SELECT icd_title, icd_code 
        FROM diagnosis 
        WHERE subject_id = ?
    """
    
    rows = query_db(query, (patient_id,))
    
    if not rows:
        return "No diagnoses found for this patient."
    
    diagnoses = [f"- {row['icd_title']} (ICD: {row['icd_code']})" for row in rows]
    return "Diagnoses:\n" + "\n".join(diagnoses)


@tool
def get_patient_meds(patient_id: str) -> str:
    """
    Get active medications for a patient.
    
    Args:
        patient_id: The patient's subject_id from the database
        
    Returns:
        Unique list of medications with descriptions, or 'No medications found'.
    """
    query = """
        SELECT DISTINCT name, etcdescription 
        FROM medrecon 
        WHERE subject_id = ?
    """
    
    rows = query_db(query, (patient_id,))
    
    if not rows:
        return "No medications found for this patient."
    
    # Build unique list of medications
    seen = set()
    meds = []
    for row in rows:
        name = row['name']
        if name and name not in seen:
            seen.add(name)
            desc = row['etcdescription'] or ""
            meds.append(f"- {name}" + (f" ({desc})" if desc else ""))
    
    if not meds:
        return "No medications found for this patient."
    
    return "Active Medications:\n" + "\n".join(meds)

def get_patient_data_json(patient_id: str) -> dict:
    """
    Get structured patient data as a dict for the frontend API.
    Returns vitals, diagnoses, and medications as structured JSON.
    """
    result = {"patient_id": patient_id}

    # Vitals
    vitals_query = """
        SELECT temperature, heartrate, resprate, o2sat, sbp, dbp, charttime 
        FROM vitalsign 
        WHERE subject_id = ? 
        ORDER BY charttime DESC 
        LIMIT ?
    """
    rows = query_db(vitals_query, (patient_id, VITAL_HISTORY_LIMIT))
    if rows:
        latest_row = rows[0]
        result["vitals"] = _serialize_vitals_row(latest_row)
        result["vitals_history"] = [
            _serialize_vitals_row(row)
            for row in reversed(rows)
        ]
    else:
        result["vitals"] = None
        result["vitals_history"] = []

    # Diagnoses
    diag_query = """
        SELECT icd_title, icd_code 
        FROM diagnosis 
        WHERE subject_id = ?
    """
    rows = query_db(diag_query, (patient_id,))
    result["diagnoses"] = [
        {"title": row["icd_title"], "icd_code": row["icd_code"]}
        for row in rows
    ]

    # Medications
    med_query = """
        SELECT DISTINCT name, etcdescription 
        FROM medrecon 
        WHERE subject_id = ?
    """
    rows = query_db(med_query, (patient_id,))
    seen = set()
    meds = []
    for row in rows:
        name = row["name"]
        if name and name not in seen:
            seen.add(name)
            meds.append({
                "name": name,
                "description": row["etcdescription"] or "",
            })
    result["medications"] = meds

    return enrich_patient_data_with_reports(result)


def list_all_patient_summaries() -> list:
    """
    Dynamically scan the database and file registry to return all available patient IDs
    along with summary metadata (primary diagnosis, total diagnoses, meds count, etc.).
    """
    patients_map = {}
    ensure_database_initialized()

    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute(
            "SELECT DISTINCT subject_id FROM diagnosis "
            "UNION SELECT DISTINCT subject_id FROM vitalsign "
            "UNION SELECT DISTINCT subject_id FROM medrecon"
        )
        ids = [str(r[0]) for r in cursor.fetchall() if r[0]]

        for pid in ids:
            d_rows = cursor.execute(
                "SELECT icd_title FROM diagnosis WHERE subject_id = ? AND icd_title IS NOT NULL LIMIT 2",
                (pid,)
            ).fetchall()
            diags = [r["icd_title"] for r in d_rows if r["icd_title"]]
            primary_diag = diags[0] if diags else ""

            m_row = cursor.execute(
                "SELECT COUNT(DISTINCT name) FROM medrecon WHERE subject_id = ?",
                (pid,)
            ).fetchone()
            med_count = m_row[0] if m_row else 0

            patients_map[pid] = {
                "patient_id": pid,
                "label": f"Patient {pid}" + (f" ({primary_diag})" if primary_diag else ""),
                "primary_diagnosis": primary_diag,
                "diagnoses_sample": diags,
                "medications_count": med_count,
            }
        conn.close()
    except Exception as e:
        print(f"[List Patients Error] {e}")

    registry_path = os.path.join(_PROJECT_ROOT, "storage", "patient_files.json")
    if os.path.exists(registry_path):
        try:
            import json
            with open(registry_path, "r") as f:
                registry = json.load(f)
                for item in registry:
                    pid = str(item.get("patient_id", "")).strip()
                    if pid and pid not in patients_map:
                        patients_map[pid] = {
                            "patient_id": pid,
                            "label": f"Patient {pid}",
                            "primary_diagnosis": "",
                            "diagnoses_sample": [],
                            "medications_count": 0,
                        }
        except Exception:
            pass

    sorted_patients = sorted(
        patients_map.values(),
        key=lambda p: (len(p["patient_id"]), p["patient_id"])
    )
    return sorted_patients

    # Test with patient ID 10002428
    test_patient = "10002428"
    print("=" * 60)
    print(f"Testing Patient Context Tools - Patient ID: {test_patient}")
    print("=" * 60)
    
    print("\n📊 VITALS:")
    print(get_patient_vitals.invoke(test_patient))
    
    print("\n🏥 DIAGNOSES:")
    print(get_patient_diagnoses.invoke(test_patient))
    
    print("\n💊 MEDICATIONS:")
    print(get_patient_meds.invoke(test_patient))
