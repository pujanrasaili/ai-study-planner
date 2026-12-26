from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from database import db
from models.subject import Subject
from models.session import StudySession
from models.user import User
import os
import json
import requests
from datetime import date

schedule_bp = Blueprint("schedule", __name__)

def call_groq(prompt):
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        return None

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": os.getenv("GROQ_MODEL") or "openai/gpt-oss-20b",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
        "max_completion_tokens": 4000,
        "response_format": {"type": "json_object"}
    }

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=30
        )

        if response.status_code != 200:
            return None

        content = response.json()["choices"][0]["message"]["content"]

        return content if isinstance(content, str) else None

    except (
        requests.RequestException,
        ValueError,
        TypeError,
        KeyError,
        IndexError
    ):
        return None


def valid_hours(value, allow_zero=False):
    return (
        type(value) in (int, float)
        and (0 <= value if allow_zero else 0 < value)
        and value <= 24
    )


def valid_text(value):
    return isinstance(value, str) and bool(value.strip())


def validate_schedule(data):
    if not isinstance(data, dict):
        return False

    if not valid_text(data.get("week_summary")):
        return False

    tips = data.get("tips")

    if not isinstance(tips, list) or not all(valid_text(tip) for tip in tips):
        return False

    days = data.get("daily_plans")

    if not isinstance(days, list) or not 1 <= len(days) <= 7:
        return False

    for day in days:
        if not isinstance(day, dict):
            return False

        if not valid_text(day.get("day")):
            return False

        try:
            day_date = day.get("date")

            if date.fromisoformat(day_date).isoformat() != day_date:
                return False

        except (TypeError, ValueError):
            return False

        if not valid_hours(day.get("total_hours"), allow_zero=True):
            return False

        sessions = day.get("sessions")

        if not isinstance(sessions, list):
            return False

        for session in sessions:
            if not isinstance(session, dict):
                return False

            for field in ("subject", "topic", "time_slot"):
                if not valid_text(session.get(field)):
                    return False

            if not valid_hours(session.get("hours")):
                return False

            if "tips" in session and not isinstance(session["tips"], str):
                return False

    return True


def parse_ai_schedule(response):
    if not isinstance(response, str):
        return None

    clean = response.strip()

    if clean.startswith("```"):
        lines = clean.splitlines()

        if len(lines) < 3 or lines[-1].strip() != "```":
            return None

        clean = "\n".join(lines[1:-1]).strip()

    try:
        data = json.loads(clean)
    except (ValueError, RecursionError):
        return None

    return data if validate_schedule(data) else None


@schedule_bp.route("/generate", methods=["POST"])
@jwt_required()
def generate_schedule():
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)

    if user is None:
        return jsonify({"error": "User not found"}), 404
    subjects = Subject.query.filter_by(user_id=user_id).all()

    if not subjects:
        return jsonify({"error": "No subjects found. Add subjects first."}), 400

    subjects_info = []
    for s in subjects:
        days_left = (s.exam_date - date.today()).days
        subjects_info.append(
            f"- {s.name}: exam in {days_left} days, difficulty={s.difficulty}, "
            f"{s.hours_per_week}h/week target, {s.completed_topics}/{s.total_topics} topics done"
        )

    prompt = f"""You are an expert study coach. Create a detailed weekly study schedule for a student.

Student: {user.name}
Today: {date.today().isoformat()}

Subjects:
{chr(10).join(subjects_info)}

Generate a 7-day study plan. For each day, list specific study tasks with time slots.
Prioritize subjects with closer exam dates and higher difficulty.

Return ONLY a JSON object like this (no markdown, no explanation):
{{
  "week_summary": "Brief motivational overview",
  "daily_plans": [
    {{
      "day": "Monday",
      "date": "2025-01-01",
      "total_hours": 3,
      "sessions": [
        {{
          "subject": "Math",
          "topic": "Chapter 3: Calculus",
          "hours": 1.5,
          "time_slot": "9:00 AM - 10:30 AM",
          "tips": "Focus on integration problems"
        }}
      ]
    }}
  ],
  "tips": ["tip1", "tip2", "tip3"]
}}"""

    schedule_data = parse_ai_schedule(call_groq(prompt))

    if schedule_data is not None:
        return jsonify({
            "schedule": schedule_data,
            "ai_generated": True
        }), 200

    # Fallback when AI generation is unavailable
    return jsonify({
        "schedule": {
            "week_summary": "AI schedule generation is unavailable. Here are some general study tips.",
            "daily_plans": [],
            "tips": [
                "Study in 25-minute Pomodoro sessions",
                "Review notes within 24 hours of learning",
                "Prioritize subjects with upcoming exams"
            ]
        },
        "ai_generated": False,
        "message": "AI schedule unavailable. Check configuration or try again later."
    }), 200

@schedule_bp.route("/sessions", methods=["POST"])
@jwt_required()
def create_session():
    user_id = get_jwt_identity()
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    subject_id = data.get("subject_id")

    if type(subject_id) is not int or not 1 <= subject_id <= 2**63 - 1:
        return jsonify({"error": "Invalid subject ID"}), 400

    subject = Subject.query.filter_by(
        id=subject_id,
        user_id=user_id
    ).first()

    if subject is None:
        return jsonify({"error": "Subject not found"}), 404

    try:
        session_date = date.fromisoformat(data.get("date"))

        if session_date.isoformat() != data.get("date"):
            raise ValueError("Invalid date format")
    except (TypeError, ValueError):
        return jsonify({"error": "A valid YYYY-MM-DD date is required"}), 400

    planned_hours = data.get("planned_hours", 1.0)

    if (
        type(planned_hours) not in (int, float)
        or not 0 < planned_hours <= 24
    ):
        return jsonify({"error": "Invalid planned hours"}), 400

    session = StudySession(
        user_id=user_id,
        subject_id=subject.id,
        date=session_date,
        planned_hours=planned_hours
    )

    db.session.add(session)
    db.session.commit()

    return jsonify({
        "id": session.id,
        "message": "Session created"
    }), 201
