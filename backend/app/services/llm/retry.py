import math
import random
import time

from collections.abc import Callable
from typing import TypeVar


T = TypeVar("T")


class RetryPolicy:
    """Execute operations with bounded exponential backoff."""

    def __init__(
        self,
        max_retries: int = 2,
        base_delay: float = 1.0,
        max_delay: float = 8.0,
        jitter: float = 0.25,
        sleep: Callable[[float], None] = time.sleep,
        random_value: Callable[[], float] = random.random
    ):
        """Initialize the retry policy."""

        if (
            type(max_retries) is not int
            or not 0 <= max_retries <= 5
        ):
            raise ValueError(
                "Maximum retries must be between 0 and 5."
            )

        if (
            not math.isfinite(base_delay)
            or base_delay <= 0
        ):
            raise ValueError(
                "Base delay must be positive and finite."
            )

        if (
            not math.isfinite(max_delay)
            or max_delay < base_delay
        ):
            raise ValueError(
                "Maximum delay must be finite and "
                "at least the base delay."
            )

        if (
            not math.isfinite(jitter)
            or not 0 <= jitter <= 1
        ):
            raise ValueError(
                "Jitter must be between 0 and 1."
            )

        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.jitter = jitter

        self._sleep = sleep
        self._random_value = random_value

    def calculate_delay(
        self,
        retry_number: int
    ) -> float:
        """Calculate a bounded delay before a retry."""

        if (
            type(retry_number) is not int
            or not 1 <= retry_number <= 5
        ):
            raise ValueError(
                "Retry number must be between 1 and 5."
            )

        delay = min(
            self.base_delay * (2 ** (retry_number - 1)),
            self.max_delay
        )

        jitter_amount = (
            delay
            * self.jitter
            * self._random_value()
        )

        return min(
            delay + jitter_amount,
            self.max_delay
        )

    def execute(
        self,
        operation: Callable[[], T],
        should_retry: Callable[[Exception], bool]
    ) -> T:
        """Execute an operation using the configured retry policy."""

        for attempt in range(self.max_retries + 1):

            try:
                return operation()

            except Exception as exc:

                if attempt >= self.max_retries:
                    raise

                if not should_retry(exc):
                    raise

                delay = self.calculate_delay(
                    retry_number=attempt + 1
                )

                self._sleep(delay)

        raise RuntimeError(
            "Unexpected retry policy state."
        )
