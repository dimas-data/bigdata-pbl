"""Load the generated CSVs in data/raw/ into MongoDB Atlas.

Usage:
    export MONGO_URI="mongodb+srv://<user>:<password>@<cluster>/"   # never hardcode this
    python src/seed_data.py               # seed collections only
    python src/seed_data.py --analytics   # seed + build analytics_* collections
"""
import argparse
import json
import os
import sys

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DATA_DIR = os.path.join(BASE_DIR, "data", "raw")

DB_NAME = "LMS_Database"
COLLECTIONS = {
    "courses": "courses.csv",
    "students": "students.csv",
    "enrollments": "enrollments.csv",
}

LOW_PROGRESS_THRESHOLD = 40


def load_records(filename):
    path = os.path.join(RAW_DATA_DIR, filename)
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path} not found. Run `python src/generate_data.py` first.")
    df = pd.read_csv(path)
    # JSON round-trip converts numpy types to plain Python types that pymongo accepts
    return json.loads(df.to_json(orient="records"))


def seed_collections(db):
    for name, filename in COLLECTIONS.items():
        records = load_records(filename)
        db[name].delete_many({})
        db[name].insert_many(records)
        print(f"  {name}: {db[name].count_documents({})} documents loaded")


def build_analytics(db):
    """Same aggregations as the mongo shell scripts, writing to analytics_* collections."""
    db.enrollments.aggregate([
        {"$group": {
            "_id": "$student_id",
            "total_courses": {"$sum": 1},
            "average_progress": {"$avg": "$progress_percentage"},
            "completed_courses": {"$sum": {"$cond": [{"$eq": ["$status", "Completed"]}, 1, 0]}},
            "dropped_courses": {"$sum": {"$cond": [{"$eq": ["$status", "Dropped"]}, 1, 0]}},
        }},
        {"$out": "analytics_student_performance"},
    ])

    db.enrollments.aggregate([
        {"$group": {
            "_id": "$course_id",
            "total_students": {"$sum": 1},
            "average_progress": {"$avg": "$progress_percentage"},
            "active_students": {"$sum": {"$cond": [{"$eq": ["$status", "Active"]}, 1, 0]}},
            "completed_students": {"$sum": {"$cond": [{"$eq": ["$status", "Completed"]}, 1, 0]}},
            "dropped_students": {"$sum": {"$cond": [{"$eq": ["$status", "Dropped"]}, 1, 0]}},
        }},
        {"$out": "analytics_course_engagement"},
    ])

    db.enrollments.aggregate([
        {"$match": {"$or": [
            {"progress_percentage": {"$lt": LOW_PROGRESS_THRESHOLD}},
            {"status": "Dropped"},
        ]}},
        {"$project": {
            "_id": 0,
            "student_id": 1,
            "course_id": 1,
            "progress_percentage": 1,
            "status": 1,
            "risk_reason": {"$cond": [{"$eq": ["$status", "Dropped"]}, "Dropped course", "Low progress"]},
        }},
        {"$out": "analytics_at_risk_students"},
    ])

    for name in ("analytics_student_performance", "analytics_course_engagement", "analytics_at_risk_students"):
        print(f"  {name}: {db[name].count_documents({})} documents")


def main():
    parser = argparse.ArgumentParser(description="Seed MongoDB from data/raw/ CSVs")
    parser.add_argument("--analytics", action="store_true", help="also build analytics_* collections")
    args = parser.parse_args()

    uri = os.getenv("MONGO_URI")
    if not uri:
        print("ERROR: MONGO_URI environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    from pymongo import MongoClient

    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=10000)
        client.admin.command("ping")
        print("Connected to MongoDB Atlas successfully!")
        db = client[DB_NAME]

        print("Seeding collections...")
        seed_collections(db)

        if args.analytics:
            print("Building analytics collections...")
            build_analytics(db)

        print("SEED COMPLETE.")
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()