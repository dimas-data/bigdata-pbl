import hashlib
import os
import random
from datetime import date, timedelta

import pandas as pd
from faker import Faker

# ---------------------------------------------------------------------------
# Reproducibility
# ---------------------------------------------------------------------------
SEED = int(os.getenv("DATA_SEED", 42))
random.seed(SEED)
Faker.seed(SEED)
fake = Faker()

# Fixed reference date so last_login_date is reproducible across days
REF_DATE = date(2026, 10, 1)

# ---------------------------------------------------------------------------
# Paths (this file lives in src/, so repo root is one level up)
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DATA_DIR = os.path.join(BASE_DIR, "data", "raw")

FACULTIES = ["FSKTM", "FKEE", "FKM", "FAST", "FPTP"]
TOPICS = ["Data Science", "Cloud Architecture", "Cybersecurity", "AI Engineering", "Networks"]
MAJORS = ["Data Analytics", "Software Engineering", "Multimedia", "Security"]
STATUSES = ["Active", "Completed", "Dropped"]


def hash_name(name_string):
    return hashlib.sha256(name_string.encode("utf-8")).hexdigest()


def generate_courses(n=1000):
    return [
        {
            "course_id": f"CRS{1000 + i}",
            "course_name": f"Advanced {random.choice(TOPICS)} Level {random.randint(1, 3)}",
            "faculty": random.choice(FACULTIES),
            "credits": random.choice([2, 3, 4]),
        }
        for i in range(1, n + 1)
    ]


def generate_students(n=1000):
    students = []
    for i in range(1, n + 1):
        sid = f"STU{1000 + i}"
        raw_name = f"{fake.first_name()} {fake.last_name()}"
        students.append({
            "student_id": sid,
            "name": hash_name(raw_name),  # SHA-256 masked
            "email": f"{sid.lower()}@siswa.uthm.edu.my",
            "major": random.choice(MAJORS),
            "enrollment_year": random.choice([2023, 2024, 2025, 2026]),
        })
    return students


def generate_enrollments(student_ids, course_ids, n=1200):
    start = REF_DATE - timedelta(days=60)
    return [
        {
            "enrollment_id": f"ENR{10000 + i}",
            "student_id": random.choice(student_ids),
            "course_id": random.choice(course_ids),
            "progress_percentage": random.randint(0, 100),
            "last_login_date": fake.date_between(start_date=start, end_date=REF_DATE).strftime("%Y-%m-%d"),
            "status": random.choice(STATUSES),
        }
        for i in range(1, n + 1)
    ]


def generate_synthetic_data():
    os.makedirs(RAW_DATA_DIR, exist_ok=True)

    courses = generate_courses(1000)
    students = generate_students(1000)
    enrollments = generate_enrollments(
        [s["student_id"] for s in students],
        [c["course_id"] for c in courses],
        1200,
    )

    courses_df = pd.DataFrame(courses)
    students_df = pd.DataFrame(students)
    enrollments_df = pd.DataFrame(enrollments)

    courses_df.to_csv(os.path.join(RAW_DATA_DIR, "courses.csv"), index=False)
    students_df.to_csv(os.path.join(RAW_DATA_DIR, "students.csv"), index=False)
    enrollments_df.to_csv(os.path.join(RAW_DATA_DIR, "enrollments.csv"), index=False)

    # Flattened file for the ETL step: one row per enrollment
    output_file = os.path.join(RAW_DATA_DIR, "educational_data.csv")
    merged = (
        enrollments_df
        .merge(students_df, on="student_id", how="left")
        .merge(courses_df, on="course_id", how="left")
    )
    merged.to_csv(output_file, index=False)

    print(f"Data generated successfully at {output_file}")
    print("SUCCESS: 3,200 records generated (1000 courses, 1000 students, 1200 enrollments).")



if __name__ == "__main__":
    generate_synthetic_data()