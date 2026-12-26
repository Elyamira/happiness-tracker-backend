from collections import Counter
from datetime import datetime, timedelta, timezone
from google import genai
from google.genai import types
from app import mongo
from bson import ObjectId
import json
from flask import current_app


def safe_avg(values):
    values = [v for v in values if v is not None]
    if not values:
        return 0
    return round(sum(values) / len(values), 2)


def sleep_total_hours(entry):
    hours = entry.get("sleep_hours", 0) or 0
    minutes = entry.get("sleep_minutes", 0) or 0
    return round(hours + minutes / 60, 2)


def compact_entry(entry):
    return {
        "date": entry.get("date").isoformat() if entry.get("date") else None,
        "stress_level": entry.get("stress_level"),
        "general_feeling": entry.get("general_feeling"),
        "sleep_total_hours": sleep_total_hours(entry),
        "sport_minutes": entry.get("sport_minutes", 0),
        # "phone_usage_hours": entry.get("phone_usage_hours", 0),
        "is_workday": entry.get("is_workday", False),
        "social_activities": entry.get("social_activities", []),
        # "meals": entry.get("meals", []),
        "learning_activities": entry.get("learning_activities", []),
        "gratitude_notes": (entry.get("gratitude_notes") or "")[:200],
        "day_overview": (entry.get("day_overview") or "")[:200],
    }


def build_stats(entries):
    workdays = [e for e in entries if e.get("is_workday")]
    non_workdays = [e for e in entries if not e.get("is_workday")]

    social_counts = Counter()
    meal_counts = Counter()
    learning_counts = Counter()

    for e in entries:
        # ✅ FIXED: extract activity_type
        social_counts.update(
            a.get("activity_type")
            for a in e.get("social_activities", [])
            if isinstance(a, dict) and a.get("activity_type")
        )

        # ✅ FIXED: extract meal type
        meal_counts.update(
            m.get("type")
            for m in e.get("meals", [])
            if isinstance(m, dict) and m.get("type")
        )

        # ✅ FIXED: extract learning activity
        learning_counts.update(
            l.get("activity")
            for l in e.get("learning_activities", [])
            if isinstance(l, dict) and l.get("activity")
        )

    return {
        "days_analyzed": len(entries),
        "avg_stress": safe_avg([e.get("stress_level") for e in entries]),
        "avg_general_feeling": safe_avg([e.get("general_feeling") for e in entries]),
        "avg_sleep_hours": safe_avg([sleep_total_hours(e) for e in entries]),
        "avg_sport_minutes": safe_avg([e.get("sport_minutes", 0) for e in entries]),
        # "avg_phone_usage_hours": safe_avg([e.get("phone_usage_hours", 0) for e in entries]),
        "workday_avg_stress": safe_avg([e.get("stress_level") for e in workdays]),
        "non_workday_avg_stress": safe_avg([e.get("stress_level") for e in non_workdays]),
        "workday_avg_general_feeling": safe_avg([e.get("general_feeling") for e in workdays]),
        "non_workday_avg_general_feeling": safe_avg([e.get("general_feeling") for e in non_workdays]),
        "top_social_activities": social_counts.most_common(5),
        # "top_meals": meal_counts.most_common(5),
        "top_learning_activities": learning_counts.most_common(5),
    }


def fetch_last_month_entries(user_id):
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=30)

    cursor = mongo.db.daily_entries.find({
        "user_id": ObjectId(user_id),
        "date": {"$gte": start, "$lte": now}
    }).sort("date", 1)

    return list(cursor)


def has_recent_report(user_id):
    thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)

    report = mongo.db.ai_reports.find_one({
        "user_id": ObjectId(user_id),
        "created_at": {"$gte": thirty_days_ago}
    })

    return report


def generate_monthly_report(user_id):
    entries = fetch_last_month_entries(user_id)

    if not entries:
        return {"error": "No entries found for the last 30 days"}, 404

    compact_entries = [compact_entry(e) for e in entries]
    stats = build_stats(entries)

    client = genai.Client(api_key=current_app.config["GEMINI_API_KEY"])

    prompt = """
Analyze the user's last 30 days of wellbeing entries.

Goals:
1. Identify strongest patterns linked to better general feeling.
2. Identify strongest patterns linked to higher stress.
3. Compare workdays vs non-workdays.
4. Analyze sleep, exercise, phone usage, social activities, meals, learning activities, and vitamins.
5. Extract recurring themes from gratitude_notes and day_overview.
6. Separate:
   - observed patterns
   - tentative hypotheses
   - practical recommendations
7. Use only the provided data.
8. Do not invent facts.
9. If evidence is weak, say so clearly.
10. Return valid JSON only matching the provided schema.

Schema:
{
  "period": {
    "start": "string",
    "end": "string",
    "daysAnalyzed": 0
  },
  "summary": {
    "headline": "string",
    "overallTrend": "improving|worsening|mixed|stable",
    "confidence": "low|medium|high"
  },
  "keyObservations": [
    {
      "title": "string",
      "finding": "string",
      "evidence": "string",
      "confidence": "low|medium|high"
    }
  ],
  "bestDays": [
    {
      "date": "string",
      "whyItStoodOut": "string"
    }
  ],
  "hardestDays": [
    {
      "date": "string",
      "whyItStoodOut": "string"
    }
  ],
  "factorAnalysis": {
    "sleep": { "impact": "positive|negative|mixed|unclear", "details": "string" },
    "exercise": { "impact": "positive|negative|mixed|unclear", "details": "string" },
    "phoneUsage": { "impact": "positive|negative|mixed|unclear", "details": "string" },
    "workdayEffect": { "impact": "positive|negative|mixed|unclear", "details": "string" },
    "socialActivities": { "impact": "positive|negative|mixed|unclear", "details": "string" },
    "nutrition": { "impact": "positive|negative|mixed|unclear", "details": "string" },
    "vitamins": { "impact": "positive|negative|mixed|unclear", "details": "string" }
  },
  "themesFromNotes": ["string"],
  "recommendations": [
    {
      "title": "string",
      "why": "string",
      "action": "string"
    }
  ],
  "missingDataSuggestions": ["string"]
}
"""

    payload = {
        "stats": stats,
        "entries": compact_entries
    }

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[
            {
                "role": "user",
                "parts": [
                    {"text": prompt},
                    {"text": json.dumps(payload)}
                ]
            }
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json"
        )
    )

    try:
        parsed = json.loads(response.text)
        mongo.db.ai_reports.insert_one({
            "user_id": ObjectId(user_id),
            "created_at": datetime.now(timezone.utc),
            "report": parsed
        })
        return parsed, 200
    except json.JSONDecodeError:
        return {
            "error": "Model returned invalid JSON",
            "raw": response.text
        }, 500


def get_latest_report(user_id):
    report = mongo.db.ai_reports.find_one(
        {"user_id": ObjectId(user_id)},
        sort=[("created_at", -1)]
    )

    if not report:
        return {"data": None}, 200  # ✅ consistent

    return {
        "data": report["report"],
        "created_at": report["created_at"].isoformat()
    }, 200