from collections import defaultdict
from typing import Dict

_metrics: Dict[str, float] = defaultdict(float)


def increment(name: str, value: float = 1.0) -> None:
    _metrics[name] += value


def get_metrics() -> dict:
    return dict(_metrics)
