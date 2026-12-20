# Runtime Manager

`OperatorComplex.Runtime` 0.1.0 is a .NET 10 library for the Desktop and Simulation profiles.
It shares the Runtime v1 validator with the conformance checks in [#97](../docs/runtime-v1.md).
The Launcher and the direct PySide6 entry points continue to work with Desktop ready v1.

An independent session host passes the three Runtime v1 JSON documents and the trusted, canonical
installation root to `RuntimeManager.RunAsync`. The host supplies one provider per component and
awaits the operation until the Desktop exits. Launcher's lifetime is independent of that operation.
A competing host gets `Existing`, which Launcher can display as an existing or starting session.
The manager serializes launches for the current user and installation across both profiles because
they share a single Desktop and generation counter. Simulation without a provider fails with an
explicit option to choose Desktop. The Linux apphost ships with the [Launcher](../launcher/README.md).

## Linux installation and portable archives

The published Linux Launcher starts a second instance of its own apphost in a private, non-graphical
mode. It does not acquire the welcome window mutex. The host checks both release tags and maps the
Desktop inventory in `RELEASE_INFO.json` into the three Runtime v1 documents. Only the fixed sibling
Desktop executable is launched. The manager validates selected paths and SHA-256 values before
creating it. The release inventory detects missing and changed files but does not authenticate the
publisher. Verify the external release checksums from a trusted source before installation.

The installation ID is derived from the absolute installation directory, so an update at the same
path preserves the session lock and generation. State lives under
`$XDG_DATA_HOME/OperatorComplex/runtime/<installation-id>` or the default user data directory.
The host relays the checking, starting and ready phases with the current launch UUID over a private
pipe. Closing the channel before acknowledgement cancels the attempt. After acknowledgement the
host survives the welcome window and supervises Desktop until it exits.

For Simulation the host sets `OPERATOR_LAUNCH_PROFILE=simulation` only in the Qt child. The lesson
is a component controlled by that same Qt process. It owns its Gazebo worker and publishes the
legacy ready signal only after the first valid frame. Runtime accepts this observation against the
current session, then attaches the Simulation slot to the same process handle. Both entries share
one PID and creation time. No second simulator is started. Switching to Mock later keeps the same
Qt session alive. The profile does not install system packages or take over an external simulator.

Cancellation or a failed handoff writes `stop.request` next to the private ready file. The provider
allows eight seconds for cooperative shutdown before a forced stop of the verified owned tree.
Desktop startup defaults to 60 seconds and Simulation to 90 seconds. There are no automatic restarts.
Windows and macOS retain the direct Desktop launch path. Independent providers for those operating
systems and automatic repair of broken installations require separate platform verification.

## Lifecycle

| Phase | Transition |
| --- | --- |
| checking | The lease reserves a launch UUID and the next generation. The manager validates the graph, selected assets, hashes and provider capabilities before starting required processes. |
| starting | Required components start in dependency order. A dependent waits for its dependencies to be ready and usable. Invalid, stale and foreign events do not advance the cursor. |
| ready | Required components have confirmed readiness and still belong to this session. Enabled optional components can start afterward. |
| stopping | Desktop exit, cancellation, timeout or component failure closes readiness. The manager requests shutdown in reverse start order. |
| stopped | The host confirmed the exit of each owned process or its absence. A completed attempt leaves its snapshot and journal. |
| failed | A typed error is available. If cleanup completed, the next attempt can reserve a new generation. |
| recovery required | An interrupted attempt keeps its active marker. At the next user launch, the Linux host checks installation, UUID, generation, snapshot and journal under the installation lease. Only confirmed exits allow archiving the marker as `recovered.json`. A live owner, PID reuse or damaged evidence prevents automatic cleanup. |

The host supplies a private local state directory. On Windows it must inherit user-private ACLs.
Each installation has a stable lock file and a persisted generation. Each attempt has an atomic
`session.json`, a `journal.jsonl`, and private command channels. Journal records include action,
error code, launch identity and captured PID/creation time when available. Readers of
`session.json` should allow atomic replacement (on Windows, open with `FileShare.Delete`).

The provider binds reports and ownership checks to the exact resource it started. The manager
also checks the session and component on each report, checks the captured identity before accepting
readiness or signalling a stop, and gives cancellation and an expired deadline priority over ready.
The legacy file supplies its launch UUID. Its installation ID and generation come from the provider
handoff for the active attempt. A provider must authenticate its observation channel and recheck
ownership at the point of signalling. It either returns its newly owned handle or rolls back its
partial allocation. Provider checks, starts and stops must observe cancellation, and polling
methods must return promptly.

The configuration's ready timeout bounds each preflight check and each individual component start,
including the ready wait. The stop timeout bounds graceful stop. A verified resource may then
receive a forced stop with the same bound. The manager preserves unresolved ownership for recovery.
A failed optional branch is stopped independently and leaves the required Desktop profile available.

## Verification

Run the contract conformance checks from [Runtime v1](../docs/runtime-v1.md) and the lifecycle suite.

```sh
dotnet restore tests/runtime-manager/OperatorComplex.Runtime.Tests.csproj --locked-mode
dotnet test tests/runtime-manager/OperatorComplex.Runtime.Tests.csproj -c Release --no-restore
dotnet pack runtime/OperatorComplex.Runtime.csproj -c Release -o /tmp/operator-runtime-pack
dotnet publish launcher/OperatorComplex.Launcher.csproj -c Release -r linux-x64 --self-contained true -p:RestoreLockedMode=true -o /tmp/oc-launcher
python3 tests/launcher/check_runtime_host.py /tmp/oc-launcher
```

The last check runs the published host against a temporary cooperative Desktop fixture. Three
rounds cover a successful handoff with a competing host, a stale UUID, cancellation, a rejected
acknowledgement and an already-open Desktop. The fixture does not establish real simulator support.

The [Runtime Manager workflow](../.github/workflows/runtime-manager.yml) publishes the test-only
Linux x64 host self-contained against the resulting NuGet package. The process fixture starts the
real PySide6 window and cooperative Simulation stand-ins in subprocesses. For ten cycles per
profile it checks handoff after Launcher exit, ownership, shutdown order, absence of the session's
processes and survival of a foreign process using the same interpreter. Its output is available in
the workflow artifact. The fixture is for verification and has no distribution metadata.
