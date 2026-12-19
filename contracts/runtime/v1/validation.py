"""Reference validation for Runtime v1. The caller owns I/O and process lifecycle."""

from collections import deque
from functools import lru_cache
import json
from pathlib import Path
import stat
from uuid import UUID

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

SCHEMAS = Path(__file__).parent
IDENTITY_FIELDS = ("installation_id", "launch_id", "generation")
DEVICE_NAMES = {"CON", "PRN", "AUX", "NUL"} | {
    f"{device}{number}" for device in ("COM", "LPT") for number in range(1, 10)
}


class ContractError(ValueError):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code


def require(condition, code, detail):
    if not condition:
        raise ContractError(code, detail)


@lru_cache(maxsize=1)
def _validators():
    schemas = {
        path.name.removesuffix(".schema.json"): json.loads(path.read_text(encoding="utf-8"))
        for path in SCHEMAS.glob("*.schema.json")
    }
    registry = Registry().with_resources(
        (schema["$id"], Resource.from_contents(schema)) for schema in schemas.values()
    )
    for schema in schemas.values():
        Draft202012Validator.check_schema(schema)
    return {
        name: Draft202012Validator(schema, registry=registry)
        for name, schema in schemas.items()
    }


def validate_document(name, document):
    version = document.get("schema_version") if isinstance(document, dict) else None
    require(type(version) is int, "invalid_document", f"{name}: expected integer schema_version")
    require(version == 1, "unsupported_version", f"{name}: unsupported schema_version")
    for error in _validators()[name].iter_errors(document):
        location = "/".join(map(str, error.absolute_path))
        raise ContractError("invalid_document", f"{name}/{location}: {error.message}")


def _dependency_order(components):
    remaining = {name: len(entry["depends_on"]) for name, entry in components.items()}
    dependents = {name: [] for name in components}
    for name, entry in components.items():
        for dependency in entry["depends_on"]:
            require(dependency in components, "unknown_dependency", f"{name} needs {dependency}")
            dependents[dependency].append(name)
    ready = deque(name for name, count in remaining.items() if count == 0)
    order = []
    while ready:
        name = ready.popleft()
        order.append(name)
        for dependent in dependents[name]:
            remaining[dependent] -= 1
            if remaining[dependent] == 0:
                ready.append(dependent)
    require(len(order) == len(components), "dependency_cycle", "Distribution dependencies contain a cycle")
    return order


def _asset_paths(component):
    return [component["entrypoint"]["path"], *(asset["path"] for asset in component["resources"])]


def _profile_components(distribution):
    components = distribution["components"]
    profiles = {}
    for name in ("desktop", "simulation"):
        if name not in distribution["profiles"]:
            continue
        profile = distribution["profiles"][name]
        required = set(profile["required_components"])
        optional = set(profile["optional_components"])
        allowed = required | optional
        require(required <= components.keys(), "missing_required_component", f"{name}: required component absent")
        require(optional <= components.keys() and required.isdisjoint(optional),
                "invalid_profile", f"{name}: invalid optional components")
        require("desktop" in required, "missing_required_component", f"{name}: desktop is required")
        if name == "desktop":
            require("simulation" not in allowed, "invalid_profile", "Desktop must be usable without Simulation")
        else:
            desktop_required, desktop_optional = profiles["desktop"]
            require({*desktop_required, "simulation"} <= required, "missing_required_component",
                    "Simulation requires the Desktop base and the simulation component")
            require(desktop_optional <= allowed, "invalid_profile", "Simulation must support Desktop options")
        for component in allowed:
            dependencies = set(components[component]["depends_on"])
            limit = required if component in required else allowed
            require(dependencies <= limit, "invalid_profile", f"{name}: dependency outside {component}'s profile scope")
        profiles[name] = required, optional
    return profiles


def validate_plan(distribution, installation, configuration):
    """Validate documents together and return component IDs in dependency order."""
    for name, document in (("distribution", distribution), ("installation", installation),
                           ("configuration", configuration)):
        validate_document(name, document)
    require(UUID(installation["installation_id"]) == UUID(configuration["installation_id"]),
            "foreign_installation", "Configuration belongs to another installation")
    require(all(distribution[key] == installation[key] for key in ("release_id", "target")),
            "installation_mismatch", "Distribution does not match the installed release and target")

    components = distribution["components"]
    order = _dependency_order(components)
    profiles = _profile_components(distribution)
    require(installation["profile"] in profiles, "profile_unavailable", "Installed profile is absent from the distribution")
    profile = configuration["profile"]
    require(profile == "desktop" or installation["profile"] == profile,
            "profile_unavailable", "Requested profile is not installed")
    installed_required, installed_optional = profiles[installation["profile"]]
    installed = installation["components"]
    require(installed_required <= installed.keys(), "missing_required_component", "Installation lacks required components")
    for name, version in installed.items():
        require(name in installed_required or name in installed_optional,
                "installation_mismatch", f"{name}: component outside installed profile")
        require(components[name]["version"] == version, "installation_mismatch", f"{name}: component version differs")
        require(set(components[name]["depends_on"]) <= installed.keys(),
                "missing_dependency", f"{name}: dependency is not installed")
        for path in _asset_paths(components[name]):
            require(not any(part.split(".")[0].rstrip().upper() in DEVICE_NAMES for part in path.split("/")),
                    "path_escape", f"{name}: reserved device in asset path")
    required, optional = profiles[profile]
    enabled = set(configuration["enabled_optional_components"])
    require(enabled <= optional and enabled <= installed.keys(),
            "component_unavailable", "An enabled option is not available in the requested profile")
    selected = required | enabled
    for name in selected:
        require(set(components[name]["depends_on"]) <= selected,
                "missing_dependency", f"{name}: enable its dependencies")
    return [name for name in order if name in selected]


def check_asset_paths(distribution, selected, root: Path):
    """Check selected prevalidated paths against the trusted installation root."""
    try:
        root = root.resolve(strict=True)
    except OSError as error:
        raise ContractError("asset_unavailable", "Cannot open the installation root") from error
    for name in selected:
        for relative in _asset_paths(distribution["components"][name]):
            path = root
            try:
                for part in relative.split("/"):
                    path = path / part
                    info = path.lstat()
                    reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                    require(not (stat.S_ISLNK(info.st_mode) or reparse), "path_escape", relative)
                require(stat.S_ISREG(info.st_mode), "asset_unavailable", relative)
            except OSError as error:
                raise ContractError("asset_unavailable", relative) from error


def validate_session(distribution, installation, configuration, session):
    selected = validate_plan(distribution, installation, configuration)
    validate_document("session", session)
    require(UUID(session["installation_id"]) == UUID(installation["installation_id"]),
            "foreign_installation", "Session belongs to another installation")
    require(session["profile"] == configuration["profile"] and session["release_id"] == installation["release_id"],
            "session_mismatch", "Session does not describe the validated plan")
    require(set(session["components"]) == set(selected), "session_mismatch", "Session components differ from the plan")
    components = session["components"]

    def usable(name):
        return components[name]["state"] == "ready" and components[name]["health"] != "unhealthy"

    if session["phase"] == "starting":
        for name, component in components.items():
            if component["state"] in ("starting", "ready"):
                require(all(usable(dep) for dep in distribution["components"][name]["depends_on"]),
                        "premature_ready", f"{name}: dependencies must be ready before startup")
    if session["phase"] == "ready":
        required = distribution["profiles"][session["profile"]]["required_components"]
        require(all(usable(name) for name in required),
                "premature_ready", "All required components must be ready and usable")


def validate_event(event, session, last_sequence=0):
    """Correlate an event against a validated, active session and its channel cursor."""
    validate_document("event", event)
    for field, code in zip(IDENTITY_FIELDS, ("foreign_installation", "foreign_launch", "generation_mismatch")):
        actual, expected = event[field], session[field]
        if field != "generation":
            actual, expected = UUID(actual), UUID(expected)
        require(actual == expected, code, f"Event {field} differs from the active attempt")
    require(event["component"] in session["components"], "foreign_component", "Component is outside the plan")
    require(event["sequence"] > last_sequence, "stale_event", "Event has already been superseded")
    kind = event["event"]
    phase = session["phase"]
    if kind == "ready":
        require(phase == "starting" and session["components"][event["component"]]["state"] == "starting",
                "unexpected_ready", "Component is no longer waiting for readiness")
    elif kind in ("stop_requested", "stopped"):
        require(phase in ("stopping", "recovering"), "unexpected_event", "There is no active stop")
    else:
        require(phase not in ("stopped", "failed"), "unexpected_event", "The attempt has ended")


def adapt_legacy_ready(legacy, binding, session, last_sequence=0):
    """Adapt a legacy file using the identity captured when its channel was opened."""
    validate_document("legacy-ready", legacy)
    require(UUID(legacy["launch_id"]) == UUID(binding["launch_id"]),
            "foreign_launch", "Legacy ready.json is for another attempt")
    event = {"schema_version": 1, "event": "ready", "component": "desktop", "sequence": 1,
             **{field: binding[field] for field in IDENTITY_FIELDS}}
    validate_event(event, session, last_sequence)
    return event
