"""Retry decorator using tenacity."""

from tenacity import retry, stop_after_attempt, wait_exponential


def with_retry(attempts: int = 3, min_wait: float = 2, max_wait: float = 30):
    return retry(
        stop=stop_after_attempt(attempts),
        wait=wait_exponential(multiplier=1, min=min_wait, max=max_wait),
        reraise=True,
    )
