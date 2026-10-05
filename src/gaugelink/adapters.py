"""Passive acquisition adapters. None opens a port or issues device commands."""
from __future__ import annotations

import csv
import io
from typing import Protocol

from .contracts import MAX_BYTES, MAX_RECORDS, Refusal, decode, reading


class Adapter(Protocol):
    adapter_id: str
    media_type: str
    def parse(self, raw: bytes) -> list[dict]: ...


def _validate(records: list[dict]) -> list[dict]:
    if not 1 <= len(records) <= MAX_RECORDS:
        raise Refusal("A capture must contain 1..1000 records")
    ids = set()
    for item in records:
        reading(item)
        if item["record_id"] in ids:
            raise Refusal("Duplicate source record_id in one capture")
        ids.add(item["record_id"])
    return records


class JsonLinesAdapter:
    adapter_id = "gaugelink.jsonl.v1"
    media_type = "application/x-ndjson"

    def parse(self, raw: bytes) -> list[dict]:
        if not 0 < len(raw) <= MAX_BYTES:
            raise Refusal("Capture byte budget exceeded or empty capture")
        lines = raw.splitlines()
        if not lines or len(lines) > MAX_RECORDS or any(not line.strip() for line in lines):
            raise Refusal("Require 1..1000 nonempty JSON lines")
        return _validate([decode(line) for line in lines])


class SerialReplayAdapter:
    """GaugeLink's own CSV recording format, not a manufacturer's wire protocol."""
    adapter_id = "gaugelink.serial-replay.v1"
    media_type = "text/csv; charset=utf-8"
    fields = ["record_id", "observed_at", "quantity", "value", "unit", "stable"]

    def parse(self, raw: bytes) -> list[dict]:
        if not 0 < len(raw) <= MAX_BYTES:
            raise Refusal("Capture byte budget exceeded or empty capture")
        try:
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True))
        except (UnicodeError, csv.Error) as exc:
            raise Refusal("Invalid UTF-8 CSV recording") from exc
        if not rows or rows[0] != self.fields:
            raise Refusal("CSV recording header must match documented GaugeLink replay fields")
        items = []
        for row in rows[1:]:
            if len(row) != len(self.fields):
                raise Refusal("CSV recording field count differs from header")
            item = dict(zip(self.fields, row))
            if item["stable"] not in {"true", "false", "unknown"}:
                raise Refusal("CSV stability requires true, false, or unknown")
            item["stable"] = {"true": True, "false": False, "unknown": None}[item["stable"]]
            item["uncertainty"] = None
            items.append(item)
        return _validate(items)


ADAPTERS: dict[str, Adapter] = {adapter.adapter_id: adapter for adapter in (JsonLinesAdapter(), SerialReplayAdapter())}


def adapter_for(adapter_id: str) -> Adapter:
    if type(adapter_id) is not str:
        raise Refusal("Adapter identity must be text")
    try:
        return ADAPTERS[adapter_id]
    except KeyError as exc:
        raise Refusal("Unsupported adapter identity") from exc
