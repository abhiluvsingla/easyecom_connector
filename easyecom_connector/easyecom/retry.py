MAX_ATTEMPTS = 5
BASE_DELAY_SECONDS = 60
MAX_DELAY_SECONDS = 6 * 3600


def next_retry_delay_seconds(attempts: int) -> int:
	"""Exponential backoff: 1 min, 2 min, 4 min, ... capped at 6 hours. attempts is the count so far (>= 1)."""
	if attempts < 1:
		attempts = 1
	return min(BASE_DELAY_SECONDS * (2 ** (attempts - 1)), MAX_DELAY_SECONDS)


def should_retry(attempts: int) -> bool:
	return attempts < MAX_ATTEMPTS
