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
explicit option to choose Desktop. A host and providers for production distribution are integration
work for [#100](https://github.com/Hazernit/operator-complex-python/issues/100) and
[#102](https://github.com/Hazernit/operator-complex-python/issues/102).

## Lifecycle

| Phase | Transition |
| --- | --- |
| checking | The lease reserves a launch UUID and the next generation. The manager validates the graph, selected assets, hashes and provider capabilities before starting required processes. |
| starting | Required components start in dependency order. A dependent waits for its dependencies to be ready and usable. Invalid, stale and foreign events do not advance the cursor. |
| ready | Required components have confirmed readiness and still belong to this session. Enabled optional components can start afterward. |
| stopping | Desktop exit, cancellation, timeout or component failure closes readiness. The manager requests shutdown in reverse start order. |
| stopped | The host confirmed the exit of each owned process or its absence. A completed attempt leaves its snapshot and journal. |
| failed | A typed error is available. If cleanup completed, the next attempt can reserve a new generation. |
| recovery required | The active marker and attempt data are retained after an interrupted host or unresolved cleanup. An explicit recovery provider is tracked in [#105](https://github.com/Hazernit/operator-complex-python/issues/105). |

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
```

The [Runtime Manager workflow](../.github/workflows/runtime-manager.yml) publishes the test-only
Linux x64 host self-contained against the resulting NuGet package. The process fixture starts the
real PySide6 window and cooperative Simulation stand-ins in subprocesses. For ten cycles per
profile it checks handoff after Launcher exit, ownership, shutdown order, absence of the session's
processes and survival of a foreign process using the same interpreter. Its output is available in
the workflow artifact. The fixture is for verification and has no distribution metadata.
