from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from psc.types import Trace


@dataclass(slots=True)
class AdapterOptions:
    benchmark_name: str = "custom_benchmark"
    default_stable_prefix: str = ""
    source_path: str = ""


@dataclass(slots=True)
class RawRecord:
    payload: dict[str, Any]
    source_path: Path
    record_index: int = 0


class TraceAdapter(Protocol):
    name: str

    def adapt_record(self, record: RawRecord, options: AdapterOptions) -> Trace:
        ...

