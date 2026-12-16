from unittest.mock import MagicMock

import pytest

from backend.app.services.llm.retry import RetryPolicy


@pytest.fixture
def sleep_mock():
    """Simulate waiting without introducing real delays."""

    return MagicMock()


@pytest.fixture
def policy(sleep_mock):
    """Create a deterministic retry policy."""

    return RetryPolicy(
        max_retries=2,
        base_delay=1.0,
        max_delay=8.0,
        jitter=0,
        sleep=sleep_mock
    )


def is_retryable(error):
    """Identify simulated temporary connection failures."""

    return isinstance(error, ConnectionError)


def test_default_configuration():
    policy = RetryPolicy()

    assert policy.max_retries == 2
    assert policy.base_delay == 1.0
    assert policy.max_delay == 8.0
    assert policy.jitter == 0.25


@pytest.mark.parametrize(
    "max_retries",
    [-1, 6, 1.5, True]
)
def test_invalid_max_retries(max_retries):
    with pytest.raises(ValueError):
        RetryPolicy(max_retries=max_retries)


@pytest.mark.parametrize(
    "base_delay",
    [0, -1, float("inf"), float("nan")]
)
def test_invalid_base_delay(base_delay):
    with pytest.raises(ValueError):
        RetryPolicy(base_delay=base_delay)


@pytest.mark.parametrize(
    "max_delay",
    [0, 0.5, float("inf"), float("nan")]
)
def test_invalid_max_delay(max_delay):
    with pytest.raises(ValueError):
        RetryPolicy(max_delay=max_delay)


@pytest.mark.parametrize(
    "jitter",
    [-0.1, 1.1, float("inf"), float("nan")]
)
def test_invalid_jitter(jitter):
    with pytest.raises(ValueError):
        RetryPolicy(jitter=jitter)


@pytest.mark.parametrize(
    "retry_number,expected_delay",
    [
        (1, 1.0),
        (2, 2.0),
        (3, 4.0),
        (4, 8.0),
        (5, 8.0),
    ]
)
def test_exponential_backoff(
    policy,
    retry_number,
    expected_delay
):
    assert policy.calculate_delay(
        retry_number
    ) == expected_delay


@pytest.mark.parametrize(
    "retry_number",
    [0, -1, 6, 1.5, True]
)
def test_invalid_retry_number(
    policy,
    retry_number
):
    with pytest.raises(ValueError):
        policy.calculate_delay(retry_number)


def test_jitter_calculation():
    policy = RetryPolicy(
        base_delay=2.0,
        jitter=0.25,
        random_value=lambda: 0.5
    )

    assert policy.calculate_delay(1) == 2.25


def test_jitter_respects_maximum_delay():
    policy = RetryPolicy(
        base_delay=4.0,
        max_delay=8.0,
        jitter=1.0,
        random_value=lambda: 1.0
    )

    assert policy.calculate_delay(2) == 8.0


def test_successful_operation(
    policy,
    sleep_mock
):
    operation = MagicMock(
        return_value="Success"
    )

    result = policy.execute(
        operation=operation,
        should_retry=is_retryable
    )

    assert result == "Success"

    operation.assert_called_once()
    sleep_mock.assert_not_called()


def test_successful_operation_preserves_result(
    policy
):
    expected = {"revenue": 33820}

    result = policy.execute(
        operation=lambda: expected,
        should_retry=is_retryable
    )

    assert result is expected


def test_recovery_after_one_retry(
    policy,
    sleep_mock
):
    operation = MagicMock(
        side_effect=[
            ConnectionError("Temporary failure"),
            "Success"
        ]
    )

    result = policy.execute(
        operation=operation,
        should_retry=is_retryable
    )

    assert result == "Success"
    assert operation.call_count == 2

    sleep_mock.assert_called_once_with(1.0)


def test_recovery_after_two_retries(
    policy,
    sleep_mock
):
    operation = MagicMock(
        side_effect=[
            ConnectionError("First failure"),
            ConnectionError("Second failure"),
            "Success"
        ]
    )

    result = policy.execute(
        operation=operation,
        should_retry=is_retryable
    )

    assert result == "Success"
    assert operation.call_count == 3

    delays = [
        call.args[0]
        for call in sleep_mock.call_args_list
    ]

    assert delays == [1.0, 2.0]


def test_retry_limit_is_enforced(
    policy,
    sleep_mock
):
    operation = MagicMock(
        side_effect=ConnectionError(
            "Persistent failure"
        )
    )

    with pytest.raises(ConnectionError):
        policy.execute(
            operation=operation,
            should_retry=is_retryable
        )

    assert operation.call_count == 3
    assert sleep_mock.call_count == 2


def test_non_retryable_error(
    policy,
    sleep_mock
):
    operation = MagicMock(
        side_effect=ValueError(
            "Permanent failure"
        )
    )

    with pytest.raises(ValueError):
        policy.execute(
            operation=operation,
            should_retry=is_retryable
        )

    operation.assert_called_once()
    sleep_mock.assert_not_called()


def test_zero_retries(sleep_mock):
    policy = RetryPolicy(
        max_retries=0,
        sleep=sleep_mock
    )

    operation = MagicMock(
        side_effect=ConnectionError(
            "Temporary failure"
        )
    )

    with pytest.raises(ConnectionError):
        policy.execute(
            operation=operation,
            should_retry=is_retryable
        )

    operation.assert_called_once()
    sleep_mock.assert_not_called()


def test_original_exception_is_preserved(
    policy
):
    original_error = ConnectionError(
        "Persistent failure"
    )

    operation = MagicMock(
        side_effect=original_error
    )

    with pytest.raises(ConnectionError) as captured:
        policy.execute(
            operation=operation,
            should_retry=is_retryable
        )

    assert captured.value is original_error


def test_retry_stops_on_permanent_failure(
    policy,
    sleep_mock
):
    operation = MagicMock(
        side_effect=[
            ConnectionError("Temporary failure"),
            ValueError("Permanent failure"),
            "Unexpected success"
        ]
    )

    with pytest.raises(ValueError):
        policy.execute(
            operation=operation,
            should_retry=is_retryable
        )

    assert operation.call_count == 2

    sleep_mock.assert_called_once_with(1.0)


def test_maximum_configured_retries(
    sleep_mock
):
    policy = RetryPolicy(
        max_retries=5,
        jitter=0,
        sleep=sleep_mock
    )

    operation = MagicMock(
        side_effect=ConnectionError(
            "Persistent failure"
        )
    )

    with pytest.raises(ConnectionError):
        policy.execute(
            operation=operation,
            should_retry=is_retryable
        )

    assert operation.call_count == 6

    delays = [
        call.args[0]
        for call in sleep_mock.call_args_list
    ]

    assert delays == [
        1.0,
        2.0,
        4.0,
        8.0,
        8.0
    ]
