"""Unit tests for the pure EasyEcom helpers. Run without a bench:

    python3 -m unittest discover -s easyecom_connector -p "test_*.py" -t .
"""

import json
import unittest

from easyecom_connector.easyecom.client import (
	TOKEN_PATH,
	EasyEcomAuthError,
	EasyEcomClient,
	EasyEcomError,
)
from easyecom_connector.easyecom.retry import (
	MAX_DELAY_SECONDS,
	next_retry_delay_seconds,
	should_retry,
)
from easyecom_connector.easyecom.signature import SIGNATURE_HEADER, sign_body, verify_signature


class FakeClock:
	def __init__(self, t=1_000_000.0):
		self.t = t

	def __call__(self):
		return self.t


class FakeTransport:
	"""Records calls and replays scripted (status, data) responses in order."""

	def __init__(self, responses):
		self.responses = list(responses)
		self.calls = []

	def __call__(self, method, url, headers, body):
		self.calls.append({"method": method, "url": url, "headers": headers, "body": body})
		return self.responses.pop(0)


def make_client(transport, clock, **kw):
	return EasyEcomClient(
		"https://api.example.test/",
		"user@example.test",
		"key",
		"secret",
		transport,
		now=clock,
		**kw,
	)


class TestSignature(unittest.TestCase):
	def test_valid_signature_passes(self):
		body = b'{"event":"order.created","id":"1"}'
		sig = sign_body("s3cret", body)
		self.assertTrue(verify_signature("s3cret", body, sig))

	def test_uppercase_and_whitespace_signature_accepted(self):
		body = b"{}"
		sig = sign_body("s3cret", body).upper()
		self.assertTrue(verify_signature("s3cret", body, f"  {sig} "))

	def test_tampered_body_rejected(self):
		sig = sign_body("s3cret", b'{"amount":1}')
		self.assertFalse(verify_signature("s3cret", b'{"amount":100}', sig))

	def test_wrong_secret_rejected(self):
		body = b"{}"
		self.assertFalse(verify_signature("other", body, sign_body("s3cret", body)))

	def test_missing_inputs_rejected(self):
		body = b"{}"
		self.assertFalse(verify_signature("", body, sign_body("", body)))
		self.assertFalse(verify_signature("s3cret", body, None))
		self.assertFalse(verify_signature("s3cret", b"", sign_body("s3cret", b"")))
		self.assertFalse(verify_signature("s3cret", body, ""))

	def test_header_name_is_defined(self):
		self.assertEqual(SIGNATURE_HEADER, "X-Easyecom-Signature")


class TestRetry(unittest.TestCase):
	def test_backoff_doubles_and_caps(self):
		self.assertEqual(next_retry_delay_seconds(1), 60)
		self.assertEqual(next_retry_delay_seconds(2), 120)
		self.assertEqual(next_retry_delay_seconds(3), 240)
		self.assertEqual(next_retry_delay_seconds(50), MAX_DELAY_SECONDS)

	def test_zero_attempts_treated_as_first(self):
		self.assertEqual(next_retry_delay_seconds(0), 60)

	def test_should_retry_stops_at_max(self):
		self.assertTrue(should_retry(4))
		self.assertFalse(should_retry(5))


class TestClientToken(unittest.TestCase):
	def test_fetches_token_and_sends_bearer(self):
		clock = FakeClock()
		t = FakeTransport(
			[
				(200, {"token": "tok1", "expires_in": 3600}),
				(200, {"orders": []}),
			]
		)
		client = make_client(t, clock)
		self.assertEqual(client.request("GET", "/orders"), {"orders": []})

		self.assertEqual(t.calls[0]["url"], "https://api.example.test" + TOKEN_PATH)
		self.assertEqual(t.calls[1]["headers"]["Authorization"], "Bearer tok1")
		self.assertEqual(t.calls[1]["url"], "https://api.example.test/orders")

	def test_reuses_valid_token(self):
		clock = FakeClock()
		t = FakeTransport([(200, {"token": "tok1", "expires_in": 3600}), (200, {}), (200, {})])
		client = make_client(t, clock)
		client.request("GET", "/a")
		client.request("GET", "/b")
		token_calls = [c for c in t.calls if c["url"].endswith(TOKEN_PATH)]
		self.assertEqual(len(token_calls), 1)

	def test_refreshes_inside_margin(self):
		clock = FakeClock()
		t = FakeTransport(
			[
				(200, {"token": "tok1", "expires_in": 3600}),
				(200, {}),
				(200, {"token": "tok2", "expires_in": 3600}),
				(200, {}),
			]
		)
		client = make_client(t, clock)
		client.request("GET", "/a")
		clock.t += 3600 - 100  # 100s left, inside the 300s margin
		client.request("GET", "/b")
		self.assertEqual(t.calls[-1]["headers"]["Authorization"], "Bearer tok2")

	def test_on_token_callback_receives_new_token(self):
		clock = FakeClock()
		seen = []
		t = FakeTransport([(200, {"token": "tok1", "expires_in": 600}), (200, {})])
		client = make_client(t, clock, on_token=lambda tok, exp: seen.append((tok, exp)))
		client.request("GET", "/a")
		self.assertEqual(seen, [("tok1", clock.t + 600)])

	def test_seeded_valid_token_skips_auth_call(self):
		clock = FakeClock()
		t = FakeTransport([(200, {})])
		client = make_client(t, clock, token="cached", token_expires_at=clock.t + 3000)
		client.request("GET", "/a")
		self.assertEqual(len(t.calls), 1)
		self.assertEqual(t.calls[0]["headers"]["Authorization"], "Bearer cached")

	def test_401_forces_one_refresh_then_succeeds(self):
		clock = FakeClock()
		t = FakeTransport(
			[
				(200, {"token": "old", "expires_in": 3600}),
				(401, {"error": "expired"}),
				(200, {"token": "new", "expires_in": 3600}),
				(200, {"ok": True}),
			]
		)
		client = make_client(t, clock)
		self.assertEqual(client.request("GET", "/a"), {"ok": True})
		self.assertEqual(t.calls[-1]["headers"]["Authorization"], "Bearer new")

	def test_401_twice_raises(self):
		clock = FakeClock()
		t = FakeTransport(
			[
				(200, {"token": "old", "expires_in": 3600}),
				(401, {}),
				(200, {"token": "new", "expires_in": 3600}),
				(401, {}),
			]
		)
		client = make_client(t, clock)
		with self.assertRaises(EasyEcomError) as cm:
			client.request("GET", "/a")
		self.assertEqual(cm.exception.status, 401)

	def test_auth_failure_raises_auth_error(self):
		clock = FakeClock()
		t = FakeTransport([(403, {"message": "bad credentials"})])
		client = make_client(t, clock)
		with self.assertRaises(EasyEcomAuthError):
			client.request("GET", "/a")

	def test_server_error_raises_without_retry(self):
		clock = FakeClock()
		t = FakeTransport([(200, {"token": "tok", "expires_in": 3600}), (500, {"message": "boom"})])
		client = make_client(t, clock)
		with self.assertRaises(EasyEcomError) as cm:
			client.request("GET", "/a")
		self.assertEqual(cm.exception.status, 500)
		self.assertEqual(len(t.calls), 2)

	def test_credentials_sent_only_to_token_endpoint(self):
		clock = FakeClock()
		t = FakeTransport([(200, {"token": "tok", "expires_in": 3600}), (200, {})])
		client = make_client(t, clock)
		client.request("GET", "/a", payload={"x": 1})
		self.assertIn(b"api_secret", t.calls[0]["body"])
		self.assertNotIn(b"api_secret", t.calls[1]["body"])
		self.assertEqual(json.loads(t.calls[1]["body"]), {"x": 1})


if __name__ == "__main__":
	unittest.main()
