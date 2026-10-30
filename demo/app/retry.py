"""Retry helpers for async calls and streams.

Both helpers use exponential backoff with full jitter. A failure is retried
only when it is one of the caller's retryable exception types. ``max_retries``
counts tries after the first attempt.
"""

from collections.abc import AsyncIterator, Awaitable, Callable
from typing import TypeVar

from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_random_exponential

BASE_DELAY = 0.5
MAX_DELAY = 5.0
T = TypeVar("T")
RetryExceptions = type[BaseException] | tuple[type[BaseException], ...]
_EMPTY = object()


def _retrying(retry_exceptions: RetryExceptions, max_retries: int) -> AsyncRetrying:
    """Build the shared backoff policy.

    The wait is a random value up to ``BASE_DELAY * 2 ** attempt``, capped at
    ``MAX_DELAY``.
    """
    return AsyncRetrying(
        stop=stop_after_attempt(max_retries + 1),
        wait=wait_random_exponential(multiplier=BASE_DELAY, max=MAX_DELAY),
        retry=retry_if_exception_type(retry_exceptions),
        reraise=True,
    )


async def _aclose(stream: AsyncIterator[object]) -> None:
    """Close an async iterator when it provides ``aclose``."""
    aclose = getattr(stream, "aclose", None)
    if aclose is not None:
        await aclose()


async def call_with_retry(
    make_call: Callable[[], Awaitable[T]],
    *,
    retry_exceptions: RetryExceptions,
    max_retries: int = 5,
) -> T:
    """Retry an async call with exponential backoff and jitter.

    ``max_retries`` counts retries after the initial call, so the total
    number of attempts is ``max_retries + 1``.
    """
    async for attempt in _retrying(retry_exceptions, max_retries):
        with attempt:
            return await make_call()
    raise AssertionError("retry loop exited without a result")


async def _empty_stream() -> AsyncIterator[T]:
    """Yield nothing. Used when the source stream has no items."""
    return
    yield


async def _rest(first: T, stream: AsyncIterator[T]) -> AsyncIterator[T]:
    """Yield the first item, then every remaining item, and close the stream."""
    try:
        yield first
        while True:
            try:
                item = await anext(stream)
            except StopAsyncIteration:
                break
            yield item
    finally:
        await _aclose(stream)


async def stream_with_retry(
    make_stream: Callable[[], AsyncIterator[T]],
    *,
    retry_exceptions: RetryExceptions,
    max_retries: int = 5,
) -> tuple[AsyncIterator[T], int]:
    """Open a stream, retrying until the first item, then return the rest.

    The returned iterator starts with the first item and continues through
    the same stream. Failures before that first item use the same policy as
    ``call_with_retry``. Later failures propagate so the caller does not see
    duplicated chunks. The integer is how many retries ran after the first try.
    """
    stream: AsyncIterator[T] | None = None
    attempts = 0

    async def open_and_first() -> T | object:
        """Open a new stream and return its first item.

        An empty stream returns ``_EMPTY``. A failure closes that attempt so
        the next retry starts a fresh stream.
        """
        nonlocal stream, attempts
        attempts += 1
        opened = make_stream()
        try:
            first_item = await anext(opened)
        except StopAsyncIteration:
            await _aclose(opened)
            return _EMPTY
        except BaseException:
            await _aclose(opened)
            raise
        stream = opened
        return first_item

    first = await call_with_retry(
        open_and_first,
        retry_exceptions=retry_exceptions,
        max_retries=max_retries,
    )
    retries = max(attempts - 1, 0)
    if first is _EMPTY or stream is None:
        return _empty_stream(), retries
    return _rest(first, stream), retries
