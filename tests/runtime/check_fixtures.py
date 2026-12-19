"""Run the same Runtime v1 conformance cases as the .NET reference consumer."""

from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from contracts.runtime.v1.validation import (  # noqa: E402
    ContractError,
    adapt_legacy_ready,
    check_asset_paths,
    validate_document,
    validate_event,
    validate_plan,
    validate_session,
)

EXAMPLES = ROOT / "contracts/runtime/v1/examples"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_paths(distribution, selected, mode):
    with TemporaryDirectory() as temporary:
        root = Path(temporary) / "installation"
        root.mkdir()
        target = root
        if mode == "symlink":
            target = Path(temporary) / "outside"
        if mode != "missing":
            for name in selected:
                component = distribution["components"][name]
                assets = [component["entrypoint"]]
                if mode != "missing-resource":
                    assets.extend(component["resources"])
                for asset in assets:
                    path = target / asset["path"]
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()
        if mode == "symlink":
            segment = distribution["components"][selected[0]]["entrypoint"]["path"].split("/")[0]
            (root / segment).symlink_to(target / segment, target_is_directory=True)
        check_asset_paths(distribution, selected, root)


def check(case):
    documents = read(EXAMPLES / f"{case.get('example', 'desktop')}.json")
    binding = deepcopy(documents["session"])
    for path, replacement in case.get("changes", {}).items():
        *parents, field = path.split("/")
        parent = documents
        for key in parents:
            parent = parent[key]
        parent[field] = replacement

    operation = case["operation"]
    if operation in documents:
        validate_document(operation, documents[operation])
        return
    inputs = [documents[key] for key in ("distribution", "installation", "configuration")]
    if operation in ("plan", "paths"):
        order = validate_plan(*inputs)
        if "order" in case and order != case["order"]:
            raise AssertionError(f"Expected plan {case['order']}, got {order}")
        if operation == "paths":
            check_paths(documents["distribution"], order, case["path_mode"])
        return

    session = documents["session"]
    validate_session(*inputs, session)
    sequence = case.get("last_sequence", 0)
    if operation == "adapt":
        event = adapt_legacy_ready(documents["legacy-ready"], binding, session, sequence)
        if event != documents["event"]:
            raise AssertionError(f"Adapted event differs from the native example: {event}")
    elif operation == "consume":
        validate_event(documents["event"], session, sequence)
    elif operation != "snapshot":
        raise AssertionError(f"Unknown operation: {operation}")


def main():
    failed = False
    for case in read(Path(__file__).with_name("cases.json")):
        actual = "ok"
        try:
            check(case)
        except ContractError as error:
            actual = error.code
        print(f"{case['name']}\t{actual}")
        if actual != case["expected"]:
            print(f"{case['name']}: expected {case['expected']}, got {actual}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
