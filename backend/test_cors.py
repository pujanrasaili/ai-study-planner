from test_auth_sessions import ApiTestCase


class CorsTests(ApiTestCase):

    def preflight(self, origin):
        return self.client.options(
            "/api/auth/register",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type, Authorization"
            }
        )

    def assert_allowed_origin(self, origin):
        response = self.preflight(origin)

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.headers.get("Access-Control-Allow-Origin"),
            origin
        )

        self.assertIn(
            "POST",
            response.headers.get("Access-Control-Allow-Methods", "")
        )

        allowed_headers = response.headers.get(
            "Access-Control-Allow-Headers", ""
        ).lower()

        self.assertIn("content-type", allowed_headers)
        self.assertIn("authorization", allowed_headers)

    def test_local_frontend_origin(self):
        self.assert_allowed_origin("http://localhost:5173")

    def test_deployed_frontend_origin(self):
        self.assert_allowed_origin(
            "https://ai-study-planner-weld.vercel.app"
        )

    def test_unapproved_origin(self):
        response = self.preflight("https://untrusted.example")

        self.assertIsNone(
            response.headers.get("Access-Control-Allow-Origin")
        )
