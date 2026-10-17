/**
 * ETL pipeline (Node.js + MongoDB)
 *
 * Flow:  data/raw/*.csv --(python src/seed_data.py)--> MongoDB
 *        MongoDB --(this script: aggregations)--> analytics_* collections
 *        analytics_* collections --(this script: export)--> data/processed/*.json
 *
 * Usage:
 *   export MONGO_URI="mongodb+srv://<user>:<password>@<cluster>/"   # never hardcode
 *   node src/pipeline/etl_pipeline.js
 */
const fs = require("fs");
const path = require("path");
const { MongoClient } = require("mongodb");

// This file lives in src/pipeline/, so the repo root is two levels up
const BASE_DIR = path.resolve(__dirname, "..", "..");
const PROCESSED_DIR = path.join(BASE_DIR, "data", "processed");

const DB_NAME = "LMS_Database";
const LOW_PROGRESS_THRESHOLD = 40;

const countIf = (field, value) => ({
  $sum: { $cond: [{ $eq: [field, value] }, 1, 0] },
});

// ---------------------------------------------------------------------------
// Transform: same aggregations as the mongosh scripts, writing to analytics_*
// ---------------------------------------------------------------------------
const PIPELINES = [
  {
    output: "analytics_student_performance",
    idName: "student_id",
    pipeline: [
      {
        $group: {
          _id: "$student_id",
          total_courses: { $sum: 1 },
          average_progress: { $avg: "$progress_percentage" },
          completed_courses: countIf("$status", "Completed"),
          dropped_courses: countIf("$status", "Dropped"),
        },
      },
      { $out: "analytics_student_performance" },
    ],
  },
  {
    output: "analytics_course_engagement",
    idName: "course_id",
    pipeline: [
      {
        $group: {
          _id: "$course_id",
          total_students: { $sum: 1 },
          average_progress: { $avg: "$progress_percentage" },
          active_students: countIf("$status", "Active"),
          completed_students: countIf("$status", "Completed"),
          dropped_students: countIf("$status", "Dropped"),
        },
      },
      { $out: "analytics_course_engagement" },
    ],
  },
  {
    output: "analytics_at_risk_students",
    idName: null, // projected without _id
    pipeline: [
      {
        $match: {
          $or: [
            { progress_percentage: { $lt: LOW_PROGRESS_THRESHOLD } },
            { status: "Dropped" },
          ],
        },
      },
      {
        $project: {
          _id: 0,
          student_id: 1,
          course_id: 1,
          progress_percentage: 1,
          status: 1,
          risk_reason: {
            $cond: [{ $eq: ["$status", "Dropped"] }, "Dropped course", "Low progress"],
          },
        },
      },
      { $out: "analytics_at_risk_students" },
    ],
  },
];

// ---------------------------------------------------------------------------
// Load: export each analytics collection to data/processed/<name>.json
// ---------------------------------------------------------------------------
async function exportCollection(db, { output, idName }) {
  const docs = await db.collection(output).find({}).toArray();

  const rows = docs.map(({ _id, ...rest }) => {
    if (rest.average_progress !== undefined) {
      rest.average_progress = Math.round(rest.average_progress * 100) / 100;
    }
    // Group results keep their key in _id; at-risk rows have no meaningful _id
    return idName ? { [idName]: _id, ...rest } : rest;
  });

  const file = path.join(PROCESSED_DIR, `${output}.json`);
  fs.writeFileSync(file, JSON.stringify(rows, null, 2));
  console.log(`  ${output}: ${rows.length} records -> ${path.relative(BASE_DIR, file)}`);
  return rows;
}

async function runEtl() {
  const uri = process.env.MONGO_URI;
  if (!uri) {
    console.error("ERROR: MONGO_URI environment variable is not set.");
    process.exit(1);
  }

  const client = new MongoClient(uri, { serverSelectionTimeoutMS: 10000 });
  try {
    await client.connect();
    const db = client.db(DB_NAME);
    console.log("Connected to MongoDB Atlas successfully!");

    const enrollmentCount = await db.collection("enrollments").countDocuments();
    if (enrollmentCount === 0) {
      throw new Error("enrollments collection is empty. Run `python src/seed_data.py` first.");
    }

    // Transform (.toArray() is required so the $out stage actually executes)
    console.log("Running aggregations...");
    for (const { pipeline } of PIPELINES) {
      await db.collection("enrollments").aggregate(pipeline).toArray();
    }

    // Load
    fs.mkdirSync(PROCESSED_DIR, { recursive: true });
    console.log("Exporting to data/processed/...");
    const results = {};
    for (const p of PIPELINES) {
      results[p.output] = await exportCollection(db, p);
    }

    // Combined file
    const combinedPath = path.join(PROCESSED_DIR, "processed_education_data.json");
    fs.writeFileSync(
      combinedPath,
      JSON.stringify(
        {
          student_performance: results.analytics_student_performance,
          course_engagement: results.analytics_course_engagement,
          at_risk_students: results.analytics_at_risk_students,
        },
        null,
        2
      )
    );
    console.log(`ETL completed successfully. Output saved to ${combinedPath}`);
  } catch (err) {
    console.error(`ERROR: ${err.message}`);
    process.exitCode = 1;
  } finally {
    await client.close();
  }
}

runEtl();