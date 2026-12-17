"""Copy this file to config.py and fill in your own local settings.

config.py is listed in .gitignore, so real credentials never reach source control.
"""

import os
from pathlib import Path

MYSQL = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "CHANGE_ME",
    "database": "capstone_cx",
}

MONGO_URI = "mongodb://localhost:27017"
MONGO_DB = "capstone_cx"

# Account that owns the warehouse and runs the ETL.
POSTGRES = {
    "host": "localhost",
    "port": 5432,
    "user": os.environ.get("USER", "postgres"),
    "password": "",
    "dbname": "capstone_cx_analytics",
}

# Read-only account used for every query written by Llama. setup_postgres.py creates it.
POSTGRES_READONLY = {
    "host": "localhost",
    "port": 5432,
    "user": "cx_readonly",
    "password": "CHANGE_ME_READONLY",
    "dbname": "capstone_cx_analytics",
}

OLLAMA_MODEL = "llama3.2:3b"
EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"

# Reviews with text that are embedded for retrieval (most recent first).
RAG_REVIEW_LIMIT = 15000

# Limits applied to every Llama-written query.
SQL_TIMEOUT_MS = 10000
SQL_ROW_LIMIT = 200

PROJECT_ROOT = Path(__file__).resolve().parent.parent
KAGGLE_DIR = PROJECT_ROOT / "data" / "raw" / "kaggle" / "olist_v2"
SYNTHETIC_DIR = PROJECT_ROOT / "data" / "raw" / "synthetic" / "v2"
SQL_DIR = PROJECT_ROOT / "sql"
LOG_DIR = PROJECT_ROOT / "logs"
MODEL_DIR = PROJECT_ROOT / "models"
EVIDENCE_DIR = PROJECT_ROOT / "evidence"
