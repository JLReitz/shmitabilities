"""Append flushed JSON Lines when SHMIT_KNOWLEDGE_TIMING_LOG is set.

Each record has a measurement name, optional scope, unit and numeric value.
Durations use seconds and each count contributes one. Names are internal.
Disabled measurement leaves files untouched. Reports are independent of logging.
"""

import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from functools import wraps
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Callable, Optional, TextIO

TIMING_LOG_ENVIRONMENT = "SHMIT_KNOWLEDGE_TIMING_LOG"
_OUTPUT: Optional[TextIO] = None
_OUTPUT_PATH: Optional[Path] = None
_OUTPUT_LOCK = Lock()


def _append(record: dict) -> None:
    """Append one measurement when the timing log is selected."""
    global _OUTPUT
    global _OUTPUT_PATH

    raw_path = os.environ.get(TIMING_LOG_ENVIRONMENT)
    if not raw_path:
        return
    line = json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
    selected_path = Path(raw_path)
    with _OUTPUT_LOCK:
        try:
            if (_OUTPUT is None) or (_OUTPUT_PATH != selected_path):
                if _OUTPUT is not None:
                    _OUTPUT.close()
                _OUTPUT = selected_path.open("a", encoding="utf-8")
                _OUTPUT_PATH = selected_path
            _OUTPUT.write(line)
            _OUTPUT.flush()
        except OSError:
            if _OUTPUT is not None:
                _OUTPUT.close()
            _OUTPUT = None
            _OUTPUT_PATH = None


@contextmanager
def measure(measurement: str, scope: Optional[str] = None) -> Iterator[None]:
    """Measure one operation and append its elapsed time.

    Args:
        measurement: Stable measurement name.
        scope: Optional operation scope for attribution.

    Yields:
        Control to the measured operation.
    """
    if not os.environ.get(TIMING_LOG_ENVIRONMENT):
        yield
        return
    started = perf_counter()
    try:
        yield
    finally:
        record = {
            "measurement": measurement,
            "unit": "seconds",
            "value": perf_counter() - started,
        }
        if scope is not None:
            record["scope"] = scope
        _append(record)


def count(measurement: str, scope: Optional[str] = None) -> None:
    """Append one count measurement.

    Args:
        measurement: Stable measurement name.
        scope: Optional operation scope for attribution.
    """
    record = {"measurement": measurement, "unit": "count", "value": 1}
    if scope is not None:
        record["scope"] = scope
    _append(record)


def timed(measurement: str, scope: Optional[Callable] = None) -> Callable:
    """Measure each call to one function.

    Args:
        measurement: Stable measurement name.
        scope: Optional callable that derives a scope from the arguments.

    Returns:
        A decorator that preserves the wrapped function's interface.
    """

    def decorate(function: Callable) -> Callable:
        @wraps(function)
        def wrapped(*args, **kwargs):
            selected_scope = scope(*args, **kwargs) if scope else None
            with measure(measurement, selected_scope):
                return function(*args, **kwargs)

        return wrapped

    return decorate
