import json
import time
from collections.abc import Callable

# ASSUMPTION: token endpoint and response shape. Replace with the real EasyEcom paths once docs are available.
TOKEN_PATH = "/api/v2/token"
TOKEN_DEFAULT_LIFETIME = 3600  # seconds, used when the response has no expires_in
TOKEN_REFRESH_MARGIN = 300  # refresh this many seconds before expiry

# transport(method, url, headers, body_bytes_or_None) -> (status_code, parsed_json_or_dict)
Transport = Callable[[str, str, dict, bytes | None], tuple[int, dict]]


class EasyEcomError(Exception):
	def __init__(self, status: int, data: dict | None = None):
		super().__init__(f"EasyEcom API error {status}")
		self.status = status
		self.data = data or {}


class EasyEcomAuthError(EasyEcomError):
	pass


class EasyEcomClient:
	def __init__(
		self,
		base_url: str,
		email: str,
		api_key: str,
		api_secret: str,
		transport: Transport,
		*,
		token: str | None = None,
		token_expires_at: float = 0,
		on_token: Callable[[str, float], None] | None = None,
		now: Callable[[], float] = time.time,
	):
		self.base_url = base_url.rstrip("/")
		self._email = email
		self._api_key = api_key
		self._api_secret = api_secret
		self._transport = transport
		self._token = token
		self._expires_at = token_expires_at
		self._on_token = on_token
		self._now = now

	def ensure_token(self, force: bool = False) -> str:
		expiring = self._now() >= self._expires_at - TOKEN_REFRESH_MARGIN
		if force or not self._token or expiring:
			self._fetch_token()
		return self._token

	def _fetch_token(self) -> None:
		body = json.dumps(
			{"email": self._email, "api_key": self._api_key, "api_secret": self._api_secret}
		).encode("utf-8")
		status, data = self._transport(
			"POST", self.base_url + TOKEN_PATH, {"Content-Type": "application/json"}, body
		)
		token = data.get("token") if isinstance(data, dict) else None
		if status != 200 or not token:
			raise EasyEcomAuthError(status, data)
		lifetime = int(data.get("expires_in") or TOKEN_DEFAULT_LIFETIME)
		self._token = token
		self._expires_at = self._now() + lifetime
		if self._on_token:
			self._on_token(self._token, self._expires_at)

	def request(self, method: str, path: str, payload: dict | None = None) -> dict:
		"""Call the API with a valid token. On a 401 it refreshes the token once and retries."""
		body = json.dumps(payload).encode("utf-8") if payload is not None else None
		for attempt in (1, 2):
			token = self.ensure_token()
			headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
			status, data = self._transport(method, self.base_url + path, headers, body)
			if status == 401 and attempt == 1:
				self.ensure_token(force=True)
				continue
			if status >= 400:
				raise EasyEcomError(status, data)
			return data
		raise EasyEcomError(401)  # unreachable in practice; keeps type checkers happy
