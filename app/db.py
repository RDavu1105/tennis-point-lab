from pathlib import Path

import duckdb
import requests
import streamlit as st

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "clean" / "tennis.duckdb"
DB_URL = "https://github.com/RDavu1105/tennis-point-lab/releases/download/data-v1/tennis.duckdb"


def download_database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp_path = DB_PATH.with_suffix(".part")
    with requests.get(DB_URL, stream=True, timeout=60) as response:
        response.raise_for_status()
        with open(temp_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)
    temp_path.rename(DB_PATH)


@st.cache_resource(show_spinner="Downloading the database (first launch only)...")
def get_connection():
    if not DB_PATH.exists():
        download_database()
    return duckdb.connect(str(DB_PATH), read_only=True)
