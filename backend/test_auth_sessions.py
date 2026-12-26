import os
import secrets
import unittest
from unittest.mock import patch

with patch.dict(os.environ, {
    "DATABASE_URL": "sqlite:///:memory:",
    "JWT_SECRET_KEY": secrets.token_hex(32),
    "GROQ_API_KEY": ""
}):
    from app import app as bootstrap_app, create_app
    from database import db
    from models.user import User
    from models.session import StudySession

with bootstrap_app.app_context():
    db.session.remove()
    db.engine.dispose()


class ApiTestCase(unittest.TestCase):

    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "JWT_SECRET_KEY": secrets.token_hex(32)
        })
        self.client = self.app.test_client()
        self.addCleanup(self.dispose_app)

    def dispose_app(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()

    def register(self, email="student@example.com"):
        response = self.client.post("/api/auth/register", json={
            "name": "Test Student",
            "email": email,
            "password": "TestPassword123!"
        })
        self.assertEqual(response.status_code, 201)
        return response.get_json()

    def headers(self, account):
        return {
            "Authorization": "Bearer " + account["token"]
        }


class AuthenticationTests(ApiTestCase):

    def test_valid_registration(self):
        account = self.register()
        self.assertIn("token", account)

        with self.app.app_context():
            user = db.session.get(User, account["user"]["id"])
            self.assertNotEqual(user.password, "TestPassword123!")

    def test_invalid_email(self):
        response = self.client.post("/api/auth/register", json={
            "name": "Student",
            "email": "invalid-email",
            "password": "TestPassword123!"
        })
        self.assertEqual(response.status_code, 400)

    def test_invalid_passwords(self):
        for password in ("short", 123, None, "        ", "x" * 257):
            with self.subTest(password=password):
                response = self.client.post("/api/auth/register", json={
                    "name": "Student",
                    "email": "student@example.com",
                    "password": password
                })
                self.assertEqual(response.status_code, 400)

        with self.app.app_context():
            self.assertEqual(User.query.count(), 0)

    def test_invalid_names(self):
        for name in ("", "   ", None, 123, "x" * 101):
            with self.subTest(name=name):
                response = self.client.post("/api/auth/register", json={
                    "name": name,
                    "email": "student@example.com",
                    "password": "TestPassword123!"
                })
                self.assertEqual(response.status_code, 400)

    def test_non_object_registration(self):
        for payload in ([], "invalid", 123, True):
            with self.subTest(payload=payload):
                response = self.client.post(
                    "/api/auth/register", json=payload
                )
                self.assertEqual(response.status_code, 400)

    def test_malformed_json(self):
        response = self.client.post(
            "/api/auth/register",
            data="{",
            content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    def test_duplicate_email(self):
        self.register()
        response = self.client.post("/api/auth/register", json={
            "name": "Another Student",
            "email": "student@example.com",
            "password": "TestPassword123!"
        })
        self.assertEqual(response.status_code, 409)

    def test_valid_login(self):
        self.register()
        response = self.client.post("/api/auth/login", json={
            "email": "student@example.com",
            "password": "TestPassword123!"
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.get_json())

    def test_incorrect_password(self):
        self.register()
        response = self.client.post("/api/auth/login", json={
            "email": "student@example.com",
            "password": "IncorrectPassword"
        })
        self.assertEqual(response.status_code, 401)

    def test_non_string_login_password(self):
        self.register()
        response = self.client.post("/api/auth/login", json={
            "email": "student@example.com",
            "password": 123
        })
        self.assertEqual(response.status_code, 400)

    def test_authenticated_profile(self):
        account = self.register()
        response = self.client.get(
            "/api/auth/me", headers=self.headers(account)
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json()["email"], "student@example.com"
        )


class SessionTests(ApiTestCase):

    def setUp(self):
        super().setUp()

        self.owner = self.register("owner@example.com")
        self.other = self.register("other@example.com")

        response = self.client.post("/api/subjects/", json={
            "name": "Software Engineering",
            "exam_date": "2030-01-01",
            "difficulty": "medium",
            "total_topics": 10
        }, headers=self.headers(self.owner))

        self.assertEqual(response.status_code, 201)
        self.subject_id = response.get_json()["id"]

    def create_session(self, account, **overrides):
        payload = {
            "subject_id": self.subject_id,
            "date": "2030-01-01",
            "planned_hours": 1.5
        }
        payload.update(overrides)

        return self.client.post(
            "/api/schedule/sessions",
            json=payload,
            headers=self.headers(account)
        )

    def test_owner_can_create_session(self):
        response = self.create_session(self.owner)
        self.assertEqual(response.status_code, 201)

        with self.app.app_context():
            session = db.session.get(
                StudySession, response.get_json()["id"]
            )
            self.assertEqual(session.user_id, self.owner["user"]["id"])
            self.assertEqual(session.subject_id, self.subject_id)

    def test_cross_user_session_rejected(self):
        response = self.create_session(self.other)
        self.assertEqual(response.status_code, 404)

        with self.app.app_context():
            self.assertEqual(StudySession.query.count(), 0)

    def test_missing_subject(self):
        response = self.create_session(
            self.owner, subject_id=999999
        )
        self.assertEqual(response.status_code, 404)

    def test_invalid_subject_ids(self):
        for value in (0, -1, True, "1", None, 2**63):
            with self.subTest(value=value):
                response = self.create_session(
                    self.owner, subject_id=value
                )
                self.assertEqual(response.status_code, 400)

    def test_invalid_session_dates(self):
        for value in ("invalid", "2030-02-30", None, 123):
            with self.subTest(value=value):
                response = self.create_session(
                    self.owner, date=value
                )
                self.assertEqual(response.status_code, 400)

    def test_invalid_planned_hours(self):
        for value in (0, -1, 25, True, "2", None):
            with self.subTest(value=value):
                response = self.create_session(
                    self.owner, planned_hours=value
                )
                self.assertEqual(response.status_code, 400)

    def test_session_requires_authentication(self):
        response = self.client.post("/api/schedule/sessions", json={
            "subject_id": self.subject_id,
            "date": "2030-01-01"
        })
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
