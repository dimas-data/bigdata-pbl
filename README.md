# Big Data Analytics Platform - Education Domain

UTHM Big Data Analytics PBL Project, Group 3 (Education / LMS).

Modernizing a Learning Management System (LMS) to track student progress and course engagement.

![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-Aggregation-47A248?logo=mongodb&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-ETL-339933?logo=nodedotjs&logoColor=white)
![Security](https://img.shields.io/badge/Security-RBAC%20%26%20Masking-d00000)
![SDG](https://img.shields.io/badge/SDG-4%20Quality%20Education-C5192D)
![Use](https://img.shields.io/badge/Use-Educational%20%26%20Research-808080)

## Group 3 Members
* Ainul Nur'ain Binti Mohd Sayuti
* Dimas Aditya Bin Mardani
* Muhammad Asyraaf Bin Abdullah
* Nur Hakimah Binti Mat Asri
* Puteri Dania Qistina Binti Azaharuddin

## Category Focus
* FERPA compliance
* Learning analytics
* Student data privacy

## Architecture

```
generate_data.py        seed_data.py              etl_pipeline.js
      |                      |                          |
      v                      v                          v
 data/raw/*.csv  ----->  MongoDB Atlas  ----->  analytics_* collections
 (synthetic data)       (LMS_Database)                  |
                                                        v
                                              data/processed/*.json
```

1. **Generate:** `src/generate_data.py` creates reproducible synthetic data as CSVs in `data/raw/`.
2. **Seed:** `src/seed_data.py` loads those CSVs into MongoDB Atlas.
3. **ETL:** `src/pipeline/etl_pipeline.js` runs the aggregation pipelines in MongoDB, then exports the results as JSON to `data/processed/`.

## Project Structure

```
.
├── data/
│   ├── raw/                  # generated CSVs (courses, students, enrollments, educational_data)
│   └── processed/            # ETL output (analytics_*.json, processed_education_data.json)
├── src/
│   ├── generate_data.py      # synthetic data generator
│   ├── seed_data.py          # CSV -> MongoDB loader
│   └── pipeline/
│       └── etl_pipeline.js   # aggregations + JSON export
├── package.json              # Node dependencies (mongodb driver)
├── requirements.txt          # Python dependencies
└── README.md
```

## Prerequisites

* Python 3.9+
* Node.js 18+
* A MongoDB Atlas cluster (only needed for the seed and ETL steps)

## Setup

```bash
# Python dependencies
pip install -r requirements.txt

# Node dependencies
npm install
```

### MongoDB credentials

The connection string is read from the `MONGO_URI` environment variable. **Never hardcode it in source files or commit it.**

```bash
export MONGO_URI="mongodb+srv://<user>:<password>@<cluster>/"
```

In GitHub Actions, store it as a repository secret named `MONGO_URI` and pass it to the seed and ETL steps:

```yaml
env:
  MONGO_URI: ${{ secrets.MONGO_URI }}
```

## Usage

```bash
# 1. Generate synthetic data -> data/raw/
python src/generate_data.py

# 2. Load it into MongoDB (add --analytics to also build the analytics_* collections)
python src/seed_data.py

# 3. Run the ETL -> data/processed/
node src/pipeline/etl_pipeline.js
```

Step 1 needs no database and works offline. Steps 2 and 3 require `MONGO_URI`.

### Reproducible data

Generation is seeded (default `42`), so the same seed always produces the same CSVs. Override it with:

```bash
DATA_SEED=7 python src/generate_data.py
```

## Data Model

Database: `LMS_Database`

| Collection | Fields |
|---|---|
| `courses` | `course_id`, `course_name`, `faculty`, `credits` |
| `students` | `student_id`, `name` (SHA-256 hash), `email`, `major`, `enrollment_year` |
| `enrollments` | `enrollment_id`, `student_id`, `course_id`, `progress_percentage`, `last_login_date`, `status` |

Default volume: 1,000 courses, 1,000 students, 1,200 enrollments (3,200 records).
`status` is one of `Active`, `Completed`, `Dropped`.

## Analytics Outputs

The ETL builds three collections and exports each as JSON to `data/processed/`:

| Output | Description |
|---|---|
| `analytics_student_performance` | Per student: total courses, average progress, completed and dropped counts |
| `analytics_course_engagement` | Per course: total students, average progress, active, completed and dropped counts |
| `analytics_at_risk_students` | Enrollments with progress below 40% or status `Dropped`, with a `risk_reason` |

A combined file, `processed_education_data.json`, contains all three.

## Data Privacy

* All data is **synthetic**, generated with [Faker](https://faker.readthedocs.io/). No real student records are used.
* Student names are masked with **SHA-256** before they are stored or exported, so raw names never reach the database or the CSVs. Note that hashing is pseudonymization, not full anonymization, and low-entropy values can be reversed by dictionary attack. A production system would add a secret salt or tokenization.
* Credentials are supplied through environment variables and GitHub secrets only.
* `data/raw/` and `data/processed/` hold generated output and can be added to `.gitignore` if you prefer not to commit them.
