import os
import json
from copy import deepcopy
from unittest.mock import patch

import requests

from test_auth_sessions import ApiTestCase


class SubjectTests(ApiTestCase):

    def setUp(self):
        super().setUp()
        self.account = self.register()
        self.auth = self.headers(self.account)

        self.payload = {
            "name": "Mathematics",
            "exam_date": "2030-01-01",
            "difficulty": "medium",
            "hours_per_week": 5,
            "total_topics": 10
        }

        response = self.create_subject()
        self.assertEqual(response.status_code, 201)
        self.subject_id = response.get_json()["id"]

    def create_subject(self, **overrides):
        payload = dict(self.payload)
        payload.update(overrides)

        return self.client.post(
            "/api/subjects/", json=payload, headers=self.auth
        )

    def update_subject(self, **payload):
        return self.client.put(
            f"/api/subjects/{self.subject_id}",
            json=payload,
            headers=self.auth
        )

    def subjects(self):
        return self.client.get(
            "/api/subjects/", headers=self.auth
        ).get_json()

    def test_valid_subject(self):
        self.assertEqual(self.subjects()[0]["name"], "Mathematics")

    def test_invalid_body(self):
        response = self.client.post(
            "/api/subjects/", json=[], headers=self.auth
        )
        self.assertEqual(response.status_code, 400)

    def test_invalid_names(self):
        for value in ("", "   ", None, 123, "x" * 101):
            with self.subTest(value=value):
                response = self.create_subject(name=value)
                self.assertEqual(response.status_code, 400)

    def test_invalid_exam_dates(self):
        for value in ("invalid", "2030-02-30", None, 123):
            with self.subTest(value=value):
                response = self.create_subject(exam_date=value)
                self.assertEqual(response.status_code, 400)

    def test_invalid_topic_counts(self):
        for value in (-1, 0, 101, True, 2.5, "10"):
            with self.subTest(value=value):
                response = self.create_subject(total_topics=value)
                self.assertEqual(response.status_code, 400)

    def test_invalid_weekly_hours(self):
        for value in (-1, 0, 41, True, "5", None):
            with self.subTest(value=value):
                response = self.create_subject(hours_per_week=value)
                self.assertEqual(response.status_code, 400)

    def test_invalid_difficulty(self):
        response = self.create_subject(difficulty="unknown")
        self.assertEqual(response.status_code, 400)

    def test_invalid_color(self):
        response = self.create_subject(color="invalid")
        self.assertEqual(response.status_code, 400)

    def test_invalid_progress(self):
        for value in (-1, 11, True, 1.5):
            with self.subTest(value=value):
                response = self.update_subject(completed_topics=value)
                self.assertEqual(response.status_code, 400)

    def test_valid_partial_update(self):
        response = self.update_subject(completed_topics=5)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.subjects()[0]["completed_topics"], 5)

    def test_invalid_update_preserves_existing_data(self):
        response = self.update_subject(
            name="Changed Name", exam_date="invalid"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.subjects()[0]["name"], "Mathematics")

    def test_cannot_reduce_total_below_completed(self):
        self.assertEqual(
            self.update_subject(completed_topics=5).status_code, 200
        )

        response = self.update_subject(total_topics=4)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.subjects()[0]["total_topics"], 10)

    def test_other_user_cannot_modify_subject(self):
        other = self.register("other@example.com")
        headers = self.headers(other)
        url = f"/api/subjects/{self.subject_id}"

        self.assertEqual(
            self.client.put(
                url, json={"name": "Changed"}, headers=headers
            ).status_code,
            404
        )

        self.assertEqual(
            self.client.delete(url, headers=headers).status_code,
            404
        )

    def test_oversized_subject_id(self):
        url = f"/api/subjects/{2**63}"

        self.assertEqual(
            self.client.put(
                url, json={"name": "Changed"}, headers=self.auth
            ).status_code,
            404
        )

        self.assertEqual(
            self.client.delete(url, headers=self.auth).status_code,
            404
        )


class AIScheduleTests(ApiTestCase):

    def setUp(self):
        super().setUp()
        self.account = self.register()
        self.auth = self.headers(self.account)

        response = self.client.post("/api/subjects/", json={
            "name": "Mathematics",
            "exam_date": "2030-01-01"
        }, headers=self.auth)

        self.assertEqual(response.status_code, 201)

        self.valid_schedule = {
            "week_summary": "Study consistently.",
            "daily_plans": [{
                "day": "Tuesday",
                "date": "2030-01-01",
                "total_hours": 2,
                "sessions": [{
                    "subject": "Mathematics",
                    "topic": "Algebra",
                    "hours": 2,
                    "time_slot": "09:00-11:00",
                    "tips": "Practice examples."
                }]
            }],
            "tips": ["Take breaks."]
        }

    def generate(self):
        return self.client.post(
            "/api/schedule/generate", headers=self.auth
        )

    def assert_fallback(self, response):
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertFalse(result["ai_generated"])
        self.assertEqual(result["schedule"]["daily_plans"], [])

    def test_valid_ai_response(self):
        with patch(
            "routes.schedule.call_groq",
            return_value=json.dumps(self.valid_schedule)
        ):
            response = self.generate()

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["ai_generated"])
        self.assertEqual(
            response.get_json()["schedule"], self.valid_schedule
        )

    def test_markdown_wrapped_json(self):
        content = "```json\n" + json.dumps(self.valid_schedule) + "\n```"

        with patch("routes.schedule.call_groq", return_value=content):
            response = self.generate()

        self.assertTrue(response.get_json()["ai_generated"])

    def test_malformed_json(self):
        with patch("routes.schedule.call_groq", return_value="{invalid"):
            self.assert_fallback(self.generate())

    def test_invalid_ai_structures(self):
        invalid = [
            [],
            {},
            {"daily_plans": "invalid structure"},
            {"daily_plans": []}
        ]

        bad = deepcopy(self.valid_schedule)
        bad["daily_plans"][0]["sessions"] = "invalid"
        invalid.append(bad)

        bad = deepcopy(self.valid_schedule)
        bad["daily_plans"][0]["sessions"][0]["hours"] = -2
        invalid.append(bad)

        bad = deepcopy(self.valid_schedule)
        bad["tips"] = {"invalid": True}
        invalid.append(bad)

        for payload in invalid:
            with self.subTest(payload=payload):
                with patch(
                    "routes.schedule.call_groq",
                    return_value=json.dumps(payload)
                ):
                    self.assert_fallback(self.generate())

    def test_missing_api_key(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": ""}):
            with patch("routes.schedule.requests.post") as post:
                self.assert_fallback(self.generate())
                post.assert_not_called()

    def test_provider_timeout(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}):
            with patch(
                "routes.schedule.requests.post",
                side_effect=requests.Timeout
            ):
                self.assert_fallback(self.generate())

    def test_malformed_provider_envelope(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}):
            with patch("routes.schedule.requests.post") as post:
                post.return_value.status_code = 200
                post.return_value.json.return_value = {"choices": []}
                self.assert_fallback(self.generate())

    def test_provider_error_status(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}):
            with patch("routes.schedule.requests.post") as post:
                post.return_value.status_code = 503
                self.assert_fallback(self.generate())

    def assert_provider_model(self, configured, expected):
        with patch.dict(os.environ, {
            "GROQ_API_KEY": "mock-test-key",
            "GROQ_MODEL": configured
        }):
            with patch("routes.schedule.requests.post") as post:
                post.return_value.status_code = 200
                post.return_value.json.return_value = {
                    "choices": [{
                        "message": {
                            "content": json.dumps(self.valid_schedule)
                        }
                    }]
                }

                response = self.generate()

                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.get_json()["ai_generated"])

                payload = post.call_args.kwargs["json"]

                self.assertEqual(payload["model"], expected)

                self.assertEqual(
                    payload["response_format"],
                    {"type": "json_object"}
                )

    def test_default_provider_model(self):
        self.assert_provider_model("", "openai/gpt-oss-20b")

    def test_configurable_provider_model(self):
        self.assert_provider_model(
            "custom-test-model",
            "custom-test-model"
        )

    def test_generation_requires_subjects(self):
        other = self.register("no-subjects@example.com")

        with patch("routes.schedule.call_groq") as ai:
            response = self.client.post(
                "/api/schedule/generate",
                headers=self.headers(other)
            )

            self.assertEqual(response.status_code, 400)
            ai.assert_not_called()
