"""Privacy-module error handling — exceptions that cannot leak PII.

Any exception raised while handling text that may contain PII risks embedding
a fragment of that text in its message (regex errors, DB driver errors quoting
parameters, etc.). Everything inside the privacy engine therefore crosses this
boundary: `redact_privacy_errors` catches any exception and re-raises a
`PrivacyEngineError` whose message contains ONLY the original exception's
class name — never its message content.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import wraps
from typing import ParamSpec, TypeVar

P = ParamSpec("P")
T = TypeVar("T")


class PrivacyEngineError(Exception):
    """Raised in place of any internal privacy-engine exception. The message
    is always redacted to the original exception's class name."""

    def __init__(self, stage: str, original: BaseException) -> None:
        super().__init__(f"privacy engine failure in {stage}: {type(original).__name__} (message redacted)")
        self.stage = stage
        self.original_type = type(original).__name__


def redact_privacy_errors(stage: str) -> Callable[[Callable[P, Awaitable[T]]], Callable[P, Awaitable[T]]]:
    """Decorator for async privacy functions: re-raise anything as a redacted
    PrivacyEngineError (PrivacyEngineError itself passes through unchanged)."""

    def decorator(fn: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
        @wraps(fn)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            try:
                return await fn(*args, **kwargs)
            except PrivacyEngineError:
                raise
            except BaseException as exc:  # noqa: BLE001 — deliberate blanket redaction boundary
                raise PrivacyEngineError(stage, exc) from None  # `from None`: no chained message leak
        return wrapper

    return decorator
