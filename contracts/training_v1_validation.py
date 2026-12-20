"""Offline acceptance checks for the proposed training v1 format.

Only the contract test environment needs jsonschema. No Desktop, ROS or API imports.
"""
import argparse
from collections import Counter
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation, localcontext
import hashlib
import json
from pathlib import Path
import sys

from jsonschema import Draft202012Validator, FormatChecker


_SCHEMA_BYTES = Path(__file__).with_name("training-v1.schema.json").read_bytes()
try:
    _UTC_FORMAT = FormatChecker(["date-time"])
except KeyError as exc:
    raise RuntimeError(
        "RFC 3339 validation unavailable. Install tests/requirements-contracts.txt in the test environment."
    ) from exc
_VALIDATOR = Draft202012Validator(json.loads(_SCHEMA_BYTES), format_checker=_UTC_FORMAT)
_EXACT_VALIDATOR = Draft202012Validator(json.loads(_SCHEMA_BYTES, parse_float=Decimal), format_checker=_UTC_FORMAT)
_MAX_FLOAT = Decimal.from_float(sys.float_info.max)
_INVALID_NUMBER = object()


def _unique_pairs(pairs: list[tuple]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def _read_float(token: str):
    try:
        return Decimal(token)
    except InvalidOperation:
        # A zero significand stays zero even if its exponent exceeds Decimal's range.
        significand = token.lower().split("e", 1)[0]
        if not any(digit in significand for digit in "123456789"):
            return Decimal("-0" if token.startswith("-") else "0")
        return _INVALID_NUMBER


def _check_json(value, path: str) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            key.encode("utf-8")
            _check_json(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _check_json(item, f"{path}[{index}]")
    elif isinstance(value, str):
        value.encode("utf-8")
    elif value is _INVALID_NUMBER:
        raise ValueError(f"{path}: number outside finite range")
    elif isinstance(value, Decimal):
        if not value.is_finite() or value.copy_abs() > _MAX_FLOAT:
            raise ValueError(f"{path}: number outside finite range")
        if value and float(value) == 0.0:
            raise ValueError(f"{path}: nonzero number underflows to zero")
    elif type(value) in (int, float) and not -sys.float_info.max <= value <= sys.float_info.max:
        raise ValueError(f"{path}: number outside finite range")


def _check_schema(doc, validator: Draft202012Validator) -> None:
    error = next(validator.iter_errors(doc), None)
    if error is not None:
        kind = doc.get("type") if isinstance(doc, dict) else None
        if kind in ("telemetry", "event", "mission", "state"):
            # Avoid the generic oneOf error and diagnostics for the three unrelated types.
            specific = validator.evolve(schema={"$ref": f"#/$defs/{kind}"})
            error = next(specific.iter_errors(doc), error)
            while error.context:
                error = error.context[0]
        raise ValueError(f"{error.json_path}: invalid {error.validator}")


def _project_numbers(value):
    if isinstance(value, dict):
        return {key: _project_numbers(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_project_numbers(item) for item in value]
    return float(value) if isinstance(value, Decimal) else value


def _read_document(raw: str | bytes) -> tuple[dict, dict]:
    text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    with localcontext() as context:
        context.traps[InvalidOperation] = True
        doc = json.loads(text, object_pairs_hook=_unique_pairs, parse_float=_read_float)
    _check_json(doc, "$")
    _check_schema(doc, _EXACT_VALIDATOR)
    if type(doc["schema_version"]) is not int:
        raise ValueError("$.schema_version: expected integer token")
    if doc["type"] == "telemetry":
        for index, reading in enumerate(doc["ranges"] or ()):
            if reading["range_m"] is not None and reading["range_m"] > reading["max_range_m"]:
                raise ValueError(f"$.ranges[{index}].range_m: exceeds max_range_m")
    if doc["type"] == "mission" and doc["status"] is not None:
        index, size, status = doc["waypoint_index"], len(doc["waypoints"]), doc["status"]
        if (type(index) is not int or index > size
                or (status in ("RUNNING", "PAUSED") and index == size)
                or (status == "COMPLETED" and index != size)):
            raise ValueError("$.waypoint_index: inconsistent with status or route length")
    projected = _project_numbers(doc)
    # Exact in-range inputs can still round past an exclusive bound in the public output.
    _check_schema(projected, _VALIDATOR)
    return doc, projected


def read_document(raw: str | bytes) -> dict:
    """Validate the source numbers and return the usual Python JSON value types."""
    _, projected = _read_document(raw)
    return projected


def read_dataset(records: Iterable[str | bytes], *, complete: bool = False) -> list[dict]:
    """Read one immutable export or sequence of frames, preserving arrival order.

    Complete exports must resolve all references internally. A fragment may refer
    to platforms and missions outside that fragment. One snapshot per mission ID.
    """
    documents = []
    platforms = set()
    missions = {}
    events = set()
    elapsed = {}
    for number, raw in enumerate(records, 1):
        try:
            exact, doc = _read_document(raw)
            if documents and documents[0]["dataset_id"] != doc["dataset_id"]:
                raise ValueError("$.dataset_id: mixed datasets")
            kind, platform = doc["type"], doc["platform_id"]
            if kind in ("telemetry", "state"):
                platforms.add(platform)
            if kind == "telemetry" and doc["elapsed_s"] is not None:
                key = (doc["scene_id"], platform, doc["source"])
                if exact["elapsed_s"] < elapsed.get(key, 0):
                    raise ValueError("$.elapsed_s: time moved backwards")
                elapsed[key] = exact["elapsed_s"]
            if kind == "mission":
                if doc["mission_id"] in missions:
                    raise ValueError("$.mission_id: duplicate mission")
                missions[doc["mission_id"]] = platform
            if kind == "event":
                if doc["event_id"] in events:
                    raise ValueError("$.event_id: duplicate event")
                events.add(doc["event_id"])
        except ValueError as exc:
            raise ValueError(f"record {number}: {exc}") from exc
        documents.append(doc)
    if complete:
        for number, doc in enumerate(documents, 1):
            platform = doc["platform_id"]
            if platform is not None and platform not in platforms:
                raise ValueError(f"record {number}: $.platform_id: unknown platform")
            if doc["type"] == "event" and doc["mission_id"] is not None:
                if doc["mission_id"] not in missions:
                    raise ValueError(f"record {number}: $.mission_id: unknown mission")
                owner = missions[doc["mission_id"]]
                if platform is not None and owner is not None and owner != platform:
                    raise ValueError(f"record {number}: $.platform_id: mission belongs to another platform")
    return documents


def _sha256_argument(value: str) -> str:
    value = value.lower()
    if len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
        raise argparse.ArgumentTypeError("expected 64 hexadecimal digits")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check one complete training v1 JSONL export offline.")
    parser.add_argument("export", type=Path)
    parser.add_argument("--expected-sha256", type=_sha256_argument)
    args = parser.parse_args(argv)
    report = {"scope": "structure-and-references", "acceptance": "not_confirmed"}
    try:
        raw = args.export.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        report["sha256"] = digest
        if args.expected_sha256 is not None and digest != args.expected_sha256:
            raise ValueError("export SHA-256 differs from the expected value")
        if not raw:
            raise ValueError("export is empty")
        documents = read_dataset(raw.removesuffix(b"\n").split(b"\n"), complete=True)
    except (OSError, ValueError, RecursionError) as error:
        report.update(valid=False, error=str(error))
        status = 1
    else:
        report.update(
            valid=True,
            dataset_id=documents[0]["dataset_id"],
            records=len(documents),
            records_by_type=dict(Counter(document["type"] for document in documents)),
        )
        status = 0
    print(json.dumps(report, sort_keys=True))
    return status


if __name__ == "__main__":
    sys.exit(main())
