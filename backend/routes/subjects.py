from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from database import db
from models.subject import Subject
from datetime import date
import re

subjects_bp = Blueprint("subjects", __name__)

def validate_subject(data, subject=None):
    if not isinstance(data, dict):
        raise ValueError("A JSON object is required")

    defaults = {
        "name": None,
        "exam_date": None,
        "difficulty": "medium",
        "hours_per_week": 5.0,
        "color": "#6366f1",
        "total_topics": 10,
        "completed_topics": 0
    }

    values = {}

    for field, default in defaults.items():
        if field in data:
            values[field] = data[field]
        elif subject is not None:
            values[field] = getattr(subject, field)
        else:
            values[field] = default

    name = values["name"]

    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
        raise ValueError("Subject name must contain 1 to 100 characters")

    values["name"] = name.strip()

    exam_date = values["exam_date"]

    if not isinstance(exam_date, date):
        try:
            parsed = date.fromisoformat(exam_date)

            if parsed.isoformat() != exam_date:
                raise ValueError("Invalid date format")

            values["exam_date"] = parsed
        except (TypeError, ValueError):
            raise ValueError("A valid YYYY-MM-DD exam date is required")

    if values["difficulty"] not in ("easy", "medium", "hard"):
        raise ValueError("Invalid difficulty")

    hours = values["hours_per_week"]

    if type(hours) not in (int, float) or not 1 <= hours <= 40:
        raise ValueError("Weekly study hours must be between 1 and 40")

    total = values["total_topics"]
    completed = values["completed_topics"]

    if type(total) is not int or not 1 <= total <= 100:
        raise ValueError("Total topics must be between 1 and 100")

    if type(completed) is not int or not 0 <= completed <= total:
        raise ValueError("Completed topics must be between zero and total topics")

    color = values["color"]

    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("Invalid subject color")

    return values


def find_owned_subject(subject_id, user_id):
    if not 1 <= subject_id <= 2**63 - 1:
        return None

    return Subject.query.filter_by(
        id=subject_id,
        user_id=user_id
    ).first()



@subjects_bp.route("/", methods=["GET"])
@jwt_required()
def get_subjects():
    user_id = get_jwt_identity()
    subjects = Subject.query.filter_by(user_id=user_id).all()
    return jsonify([{
        "id": s.id, "name": s.name,
        "exam_date": s.exam_date.isoformat(),
        "difficulty": s.difficulty,
        "hours_per_week": s.hours_per_week,
        "color": s.color,
        "completed_topics": s.completed_topics,
        "total_topics": s.total_topics,
        "days_until_exam": (s.exam_date - date.today()).days
    } for s in subjects]), 200

@subjects_bp.route("/", methods=["POST"])
@jwt_required()
def create_subject():
    user_id = get_jwt_identity()

    try:
        values = validate_subject(request.get_json(silent=True))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    subject = Subject(user_id=user_id, **values)

    db.session.add(subject)
    db.session.commit()

    return jsonify({
        "id": subject.id,
        "name": subject.name,
        "message": "Subject created"
    }), 201


@subjects_bp.route("/<int:subject_id>", methods=["PUT"])
@jwt_required()
def update_subject(subject_id):
    user_id = get_jwt_identity()
    subject = find_owned_subject(subject_id, user_id)

    if subject is None:
        return jsonify({"error": "Subject not found"}), 404

    try:
        values = validate_subject(
            request.get_json(silent=True),
            subject=subject
        )
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    for field, value in values.items():
        setattr(subject, field, value)

    db.session.commit()

    return jsonify({"message": "Updated"}), 200


@subjects_bp.route("/<int:subject_id>", methods=["DELETE"])
@jwt_required()
def delete_subject(subject_id):
    user_id = get_jwt_identity()
    subject = find_owned_subject(subject_id, user_id)

    if subject is None:
        return jsonify({"error": "Subject not found"}), 404

    db.session.delete(subject)
    db.session.commit()

    return jsonify({"message": "Deleted"}), 200
