using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace OperatorComplex.Runtime;

public sealed class RuntimeManager
{
    // The local host can relay progress without polling or accepting a stale snapshot.
    public event Action<SessionIdentity, string>? PhaseChanged;
    // Opt in only with a provider that can establish the absence of all private resources.
    // Recovery never signals a process and runs under the same lease as a new launch.
    public Func<ProcessIdentity, ProcessOwnership>? InspectInterrupted { get; init; }

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(25);
    private readonly SessionStore store;
    private readonly IReadOnlyDictionary<string, IRuntimeProvider> providers;
    private readonly TimeProvider clock;

    public RuntimeManager(string privateUserStateRoot, IReadOnlyDictionary<string, IRuntimeProvider> providers,
        TimeProvider? clock = null)
    {
        store = new SessionStore(Path.GetFullPath(privateUserStateRoot));
        this.providers = new Dictionary<string, IRuntimeProvider>(providers, StringComparer.Ordinal);
        this.clock = clock ?? TimeProvider.System;
    }

    // The host awaits this operation independently of the Launcher, including after phase "ready".
    public async Task<RuntimeResult> RunAsync(RuntimeRequest request, CancellationToken cancellationToken = default)
    {
        var validator = new RuntimeValidator();
        try
        {
            cancellationToken.ThrowIfCancellationRequested();
            var distribution = RuntimeValidator.Parse(request.Distribution);
            var installation = RuntimeValidator.Parse(request.Installation);
            var configuration = RuntimeValidator.Parse(request.Configuration);
            var order = validator.ValidatePlan(distribution!, installation!, configuration!);
            var plan = new Plan(request.InstallationRoot, distribution!, configuration!, order);
            var directory = store.InstallationDirectory(plan.InstallationId);
            using var lease = store.TryAcquire(directory);
            if (lease is null)
                return new(RuntimeOutcome.Existing);
            if (File.Exists(Path.Combine(directory, "active.json")) &&
                (InspectInterrupted is null || !SessionStore.TryArchiveExited(directory, plan.InstallationId, InspectInterrupted)))
                return new(RuntimeOutcome.RecoveryRequired, Error: Error("ownership_unverified"));

            cancellationToken.ThrowIfCancellationRequested();
            var files = store.Begin(directory, plan.InstallationId, out var identity);
            var attempt = new Attempt(plan, identity, files, validator, providers, clock, PhaseChanged);
            return await attempt.RunAsync(cancellationToken);
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            return new(RuntimeOutcome.Cancelled);
        }
        catch (ContractException error)
        {
            return new(RuntimeOutcome.Failed, Error: Error(error.Code));
        }
        catch (JsonException)
        {
            return new(RuntimeOutcome.Failed, Error: Error("invalid_document"));
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            return new(RuntimeOutcome.Failed, Error: Error("session_io"));
        }
    }

    private static RuntimeError Error(string code) => code switch
    {
        "provider_unavailable" or "profile_unavailable" => new(code, true, "Select Desktop or install the required provider."),
        "ready_timeout" or "process_exit" or "component_unhealthy" or "provider_failure" =>
            new(code, true, "Check the local component and retry the launch."),
        "stop_timeout" or "ownership_unverified" or "session_io" =>
            new(code, false, "Inspect the session journal and local runtime state before retrying."),
        "path_escape" or "asset_unavailable" or "integrity_mismatch" =>
            new(code, false, "Repair the installation from a verified distribution."),
        _ => new(code, false, "Check the Runtime v1 configuration and installed components.")
    };

    private sealed class RuntimeFailure(RuntimeError error) : Exception
    {
        internal RuntimeError Error { get; } = error;
    }

    private sealed class DesktopClosed : Exception;
    private sealed class StartDeadline : Exception;

    private sealed class Plan
    {
        internal readonly string Root;
        internal readonly string Profile;
        internal readonly string Target;
        internal readonly string Release;
        internal readonly Guid InstallationId;
        internal readonly TimeSpan ReadyTimeout;
        internal readonly TimeSpan StopTimeout;
        internal readonly Slot[] Components;

        internal Plan(string root, JsonNode distribution, JsonNode configuration, string[] order)
        {
            Root = Path.GetFullPath(root);
            Profile = configuration["profile"]!.GetValue<string>();
            Target = distribution["target"]!.GetValue<string>();
            Release = distribution["release_id"]!.GetValue<string>();
            InstallationId = Guid.Parse(configuration["installation_id"]!.GetValue<string>());
            ReadyTimeout = TimeSpan.FromSeconds(configuration["ready_timeout_seconds"]!.GetValue<double>());
            StopTimeout = TimeSpan.FromSeconds(configuration["stop_timeout_seconds"]!.GetValue<double>());
            var required = distribution["profiles"]![Profile]!["required_components"]!.AsArray()
                .Select(id => id!.GetValue<string>()).ToHashSet(StringComparer.Ordinal);
            Components = order.Select(id => new Slot(id, distribution["components"]![id]!, required.Contains(id))).ToArray();
        }
    }

    private sealed class Slot(string id, JsonNode component, bool required)
    {
        internal readonly string Id = id;
        internal readonly bool Required = required;
        internal readonly JsonNode Component = component;
        internal readonly string[] Dependencies = component["depends_on"]!.AsArray().Select(id => id!.GetValue<string>()).ToArray();
        internal string State = "pending";
        internal string Health = "unknown";
        internal long Sequence;
        internal IRuntimeProcess? Process;
        internal ProcessIdentity? Identity;
        internal ComponentLaunch? Launch;
        internal bool StopRequested;
    }

    private sealed class Attempt(Plan plan, SessionIdentity identity, SessionFiles files, RuntimeValidator validator,
        IReadOnlyDictionary<string, IRuntimeProvider> providers, TimeProvider clock,
        Action<SessionIdentity, string>? phaseChanged)
    {
        private readonly Dictionary<string, Slot> slots = plan.Components.ToDictionary(slot => slot.Id, StringComparer.Ordinal);
        private readonly List<Slot> started = [];
        private string phase = "checking";
        private bool unconfirmedAllocation;
        private bool journalFailed;
        private RuntimeError? failure;

        internal async Task<RuntimeResult> RunAsync(CancellationToken cancellationToken)
        {
            var reason = "desktop_exit";
            try
            {
                Save();
                phaseChanged?.Invoke(identity, phase);
                foreach (var slot in plan.Components.Where(slot => slot.Required))
                    await CheckAsync(slot, cancellationToken);

                Transition("starting");
                foreach (var slot in plan.Components.Where(slot => slot.Required))
                    await StartAsync(slot, cancellationToken);
                await PollAsync(cancellationToken, ensureRequiredReady: true);
                cancellationToken.ThrowIfCancellationRequested();
                Transition("ready");

                foreach (var slot in plan.Components.Where(slot => !slot.Required))
                {
                    if (slot.Dependencies.Any(id => slots[id].State != "ready"))
                    {
                        slot.State = "failed";
                        Log("optional_failed", slot, "missing_dependency");
                        Save();
                        continue;
                    }
                    try
                    {
                        await CheckAsync(slot, cancellationToken);
                        await StartAsync(slot, cancellationToken);
                    }
                    catch (RuntimeFailure error)
                    {
                        await FailOptionalAsync(slot, error.Error);
                    }
                }
                while (true)
                {
                    await PollAsync(cancellationToken);
                    await Task.Delay(PollInterval, clock, cancellationToken);
                }
            }
            catch (DesktopClosed) { }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                reason = "cancelled";
            }
            catch (RuntimeFailure error)
            {
                failure = error.Error;
                reason = failure.Code == "ready_timeout" ? "timeout" : "failure";
            }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException)
            {
                failure = Error("session_io");
                reason = "failure";
            }
            finally
            {
                if (phase != "checking" || started.Count != 0 || reason == "cancelled")
                {
                    WriteDuringStop(() => Transition("stopping"));
                    foreach (var slot in started.AsEnumerable().Reverse())
                    {
                        var error = await StopAsync(slot, reason);
                        if (error is not null)
                        {
                            failure = error;
                            unconfirmedAllocation = true;
                            WriteDuringStop(() => Log("cleanup_failed", slot, error.Code, slot.Identity));
                        }
                        ReleaseHandle(slot);
                    }
                }

                if (journalFailed)
                    failure ??= Error("session_io");
                WriteDuringStop(() => Transition(failure is null ? "stopped" : "failed"));
                if (!unconfirmedAllocation && !journalFailed)
                    WriteDuringStop(() => File.Delete(files.ActivePath));
            }

            if (unconfirmedAllocation || journalFailed)
                return new(RuntimeOutcome.RecoveryRequired, identity, failure ?? Error("session_io"));
            if (failure is not null)
                return new(RuntimeOutcome.Failed, identity, failure);
            return new(reason == "cancelled" ? RuntimeOutcome.Cancelled : RuntimeOutcome.Stopped, identity);
        }

        private async Task CheckAsync(Slot slot, CancellationToken cancellationToken)
        {
            if (!providers.TryGetValue(slot.Id, out var provider))
                throw new RuntimeFailure(Error("provider_unavailable"));

            // Validate every required payload before allocating the first process.
            try
            {
                if (File.GetAttributes(plan.Root).HasFlag(FileAttributes.ReparsePoint))
                    throw new RuntimeFailure(Error("path_escape"));
                RuntimeValidator.CheckComponentPaths(slot.Component, plan.Root);
                var entrypoint = slot.Component["entrypoint"]!;
                slot.Launch = new(identity, slot.Id, AssetPath(entrypoint), files.DirectoryPath);
                using var deadline = new CancellationTokenSource(plan.ReadyTimeout, clock);
                using var linked = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken, deadline.Token);
                try
                {
                    foreach (var asset in slot.Component["resources"]!.AsArray().Prepend(entrypoint))
                    {
                        await using var stream = File.OpenRead(AssetPath(asset!));
                        var digest = await SHA256.HashDataAsync(stream, linked.Token);
                        if (!Convert.ToHexString(digest).Equals(asset!["sha256"]!.GetValue<string>(), StringComparison.OrdinalIgnoreCase))
                            throw new RuntimeFailure(Error("integrity_mismatch"));
                    }
                    try
                    {
                        await provider.CheckAsync(slot.Launch, plan.Target, linked.Token);
                    }
                    catch (OperationCanceledException) when (linked.IsCancellationRequested)
                    {
                        throw;
                    }
                    catch (Exception)
                    {
                        throw new RuntimeFailure(Error("provider_failure"));
                    }
                    linked.Token.ThrowIfCancellationRequested();
                }
                catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested && deadline.IsCancellationRequested)
                {
                    throw new RuntimeFailure(Error("ready_timeout"));
                }
            }
            catch (ContractException error)
            {
                throw new RuntimeFailure(Error(error.Code));
            }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException)
            {
                throw new RuntimeFailure(Error("asset_unavailable"));
            }
        }

        private string AssetPath(JsonNode asset) => Path.Combine(plan.Root,
            asset["path"]!.GetValue<string>().Replace('/', Path.DirectorySeparatorChar));

        private async Task StartAsync(Slot slot, CancellationToken cancellationToken)
        {
            cancellationToken.ThrowIfCancellationRequested();
            var startedAt = clock.GetTimestamp();
            slot.State = "starting";
            Save();
            using var deadline = new CancellationTokenSource(plan.ReadyTimeout, clock);
            using var linked = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken, deadline.Token);
            try
            {
                try
                {
                    slot.Process = await providers[slot.Id].StartAsync(slot.Launch!, linked.Token);
                }
                catch (OperationCanceledException) when (linked.IsCancellationRequested)
                {
                    throw;
                }
                catch (Exception)
                {
                    throw new RuntimeFailure(Error("provider_failure"));
                }

                started.Add(slot);
                if (GetIdentity(slot) is not { Pid: > 0 } processIdentity)
                {
                    unconfirmedAllocation = true;
                    ReleaseHandle(slot);
                    throw new RuntimeFailure(Error("ownership_unverified"));
                }
                slot.Identity = processIdentity;
                Log("process_started", slot, process: processIdentity);

                // Account for simultaneous timeout/cancellation and a completed provider handoff.
                do
                {
                    EnsureOnTime();
                    await PollAsync(linked.Token, checkDeadline: EnsureOnTime);
                    EnsureOnTime();
                    if (slot.State is "ready" or "failed")
                        return;
                    await Task.Delay(PollInterval, clock, linked.Token);
                } while (true);
            }
            catch (Exception error) when (error is StartDeadline
                || (error is OperationCanceledException && !cancellationToken.IsCancellationRequested && deadline.IsCancellationRequested))
            {
                throw new RuntimeFailure(Error("ready_timeout"));
            }

            void EnsureOnTime()
            {
                linked.Token.ThrowIfCancellationRequested();
                if (clock.GetElapsedTime(startedAt) >= plan.ReadyTimeout)
                    throw new StartDeadline();
            }
        }

        private async Task PollAsync(CancellationToken cancellationToken, bool ensureRequiredReady = false,
            Action? checkDeadline = null)
        {
            foreach (var slot in started)
            {
                if (slot.Process is null || slot.State == "failed")
                    continue;
                checkDeadline?.Invoke();
                try
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    RequireOwned(slot);

                    bool changed = false;
                    foreach (var report in ReadReports(slot))
                    {
                        checkDeadline?.Invoke();
                        cancellationToken.ThrowIfCancellationRequested();
                        changed |= ApplyReport(slot, report, cancellationToken);
                    }

                    // A ready message may have been published while the original process was exiting.
                    if (slot.State == "ready")
                        RequireOwned(slot);
                    if (slot.Health == "unhealthy" && (slot.State == "ready" || ensureRequiredReady))
                        throw new RuntimeFailure(Error("component_unhealthy"));
                    cancellationToken.ThrowIfCancellationRequested();
                    if (changed)
                        Save();
                }
                catch (RuntimeFailure error) when (!slot.Required && !cancellationToken.IsCancellationRequested)
                {
                    await FailOptionalAsync(slot, error.Error);
                }
            }

            if (ensureRequiredReady && plan.Components.Any(slot => slot.Required && slot.State != "ready"))
                throw new RuntimeFailure(Error("premature_ready"));
        }

        private bool ApplyReport(Slot slot, RuntimeReport report, CancellationToken cancellationToken)
        {
            JsonNode document;
            try
            {
                document = RuntimeValidator.Parse(report.Json)!;
                var snapshot = Snapshot();
                if (report.LegacyDesktopReady)
                {
                    if (slot.Id != "desktop")
                        throw new ContractException("foreign_component", "Only Desktop uses ready.json v1");
                    // The binding belongs to the provider handoff, never to the ready file.
                    document = validator.AdaptLegacyReady(document, Binding(slot.Launch!.Session), snapshot, slot.Sequence);
                }
                else
                {
                    validator.ValidateEvent(document, snapshot, slot.Sequence, optional: !slot.Required);
                }
                if (document["component"]!.GetValue<string>() != slot.Id)
                    throw new ContractException("foreign_component", "Event arrived through another component's channel");
            }
            catch (ContractException error)
            {
                Log("ignored_event", slot, error.Code);
                return false;
            }
            catch (JsonException)
            {
                Log("ignored_event", slot, "invalid_document");
                return false;
            }

            cancellationToken.ThrowIfCancellationRequested();
            slot.Sequence = (long)decimal.Parse(document["sequence"]!.ToJsonString(),
                System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture);
            switch (document["event"]!.GetValue<string>())
            {
                case "ready":
                    slot.State = "ready";
                    Log("component_ready", slot);
                    return true;
                case "health":
                    slot.Health = document["health"]!.GetValue<string>();
                    Log("component_health", slot, slot.Health);
                    return true;
                case "error":
                    throw new RuntimeFailure(document["error"]!.Deserialize<RuntimeError>()!);
                default:
                    return false;
            }
        }

        private void RequireOwned(Slot slot)
        {
            var ownership = Probe(slot);
            if (ownership == ProcessOwnership.Exited && slot.Id == "desktop" && phase == "ready")
                throw new DesktopClosed();
            if (ownership != ProcessOwnership.Owned)
                throw new RuntimeFailure(Error(ownership == ProcessOwnership.Exited ? "process_exit" : "ownership_unverified"));
        }

        private async Task FailOptionalAsync(Slot slot, RuntimeError error)
        {
            var affected = new HashSet<string>(StringComparer.Ordinal) { slot.Id };
            foreach (var candidate in started)
            {
                if (!candidate.Required && candidate.Dependencies.Any(affected.Contains))
                    affected.Add(candidate.Id);
            }

            foreach (var candidate in plan.Components.Reverse().Where(candidate => affected.Contains(candidate.Id)))
            {
                var cleanup = await StopAsync(candidate, error.Code == "ready_timeout" ? "timeout" : "failure");
                if (cleanup is null)
                    ReleaseHandle(candidate);
                candidate.State = "failed";
                Log("optional_failed", candidate, cleanup?.Code ?? (candidate == slot ? error.Code : "missing_dependency"));
            }
            Save();
        }

        private async Task<RuntimeError?> StopAsync(Slot slot, string reason)
        {
            if (slot.Process is null)
                return null;
            slot.State = "stopping";
            WriteDuringStop(Save);
            try
            {
                var ownership = Probe(slot);
                var outcome = "already_exited";
                if (ownership == ProcessOwnership.Unverified)
                    return Error("ownership_unverified");
                if (ownership == ProcessOwnership.Owned)
                {
                    if (!slot.StopRequested)
                    {
                        slot.StopRequested = true;
                        WriteDuringStop(() => files.WriteStop(slot.Id, reason));
                    }
                    using var grace = new CancellationTokenSource(plan.StopTimeout, clock);
                    try
                    {
                        await slot.Process.RequestStopAsync(slot.Identity!, grace.Token);
                    }
                    catch (Exception)
                    {
                        WriteDuringStop(() => Log("graceful_stop_request_failed", slot));
                    }
                    try
                    {
                        await WaitForExitAsync(slot, grace.Token);
                        outcome = "graceful";
                    }
                    catch (OperationCanceledException) when (grace.IsCancellationRequested)
                    {
                        ownership = Probe(slot);
                        if (ownership == ProcessOwnership.Unverified)
                            return Error("ownership_unverified");
                        outcome = "graceful";
                        if (ownership == ProcessOwnership.Owned)
                        {
                            using var force = new CancellationTokenSource(plan.StopTimeout, clock);
                            await slot.Process.ForceStopAsync(slot.Identity!, force.Token);
                            await WaitForExitAsync(slot, force.Token);
                            outcome = "forced";
                        }
                    }
                }
                slot.State = "stopped";
                WriteDuringStop(() => Log("component_stopped", slot, outcome, slot.Identity));
                WriteDuringStop(Save);
                return null;
            }
            catch (RuntimeFailure error)
            {
                return error.Error;
            }
            catch (Exception)
            {
                return Error("stop_timeout");
            }
        }

        private async Task WaitForExitAsync(Slot slot, CancellationToken cancellationToken)
        {
            while (true)
            {
                var ownership = Probe(slot);
                if (ownership == ProcessOwnership.Exited)
                    return;
                if (ownership == ProcessOwnership.Unverified)
                    throw new RuntimeFailure(Error("ownership_unverified"));
                await Task.Delay(PollInterval, clock, cancellationToken);
            }
        }

        private static ProcessIdentity? GetIdentity(Slot slot)
        {
            try { return slot.Process?.Owner == slot.Launch ? slot.Process?.Identity : null; }
            catch (Exception) { return null; }
        }

        private static ProcessOwnership Probe(Slot slot)
        {
            try
            {
                return slot.Process!.Owner == slot.Launch && slot.Process.Identity == slot.Identity
                    ? slot.Process.Probe(slot.Identity!)
                    : ProcessOwnership.Unverified;
            }
            catch (Exception)
            {
                return ProcessOwnership.Unverified;
            }
        }

        private static IReadOnlyList<RuntimeReport> ReadReports(Slot slot)
        {
            try { return slot.Process!.ReadReports(); }
            catch (Exception) { throw new RuntimeFailure(Error("provider_failure")); }
        }

        private void ReleaseHandle(Slot slot)
        {
            var process = slot.Process;
            slot.Process = null;
            try { process?.Dispose(); }
            catch (Exception) { journalFailed = true; }
        }

        private static JsonObject Binding(SessionIdentity session) => new()
        {
            ["installation_id"] = session.InstallationId.ToString("D"),
            ["launch_id"] = session.LaunchId.ToString("D"),
            ["generation"] = (decimal)session.Generation
        };

        private JsonObject Snapshot()
        {
            var snapshot = Binding(identity);
            snapshot["kind"] = "session";
            snapshot["schema_version"] = 1;
            snapshot["release_id"] = plan.Release;
            snapshot["profile"] = plan.Profile;
            snapshot["phase"] = phase;
            snapshot["components"] = new JsonObject(slots.Select(entry =>
                new KeyValuePair<string, JsonNode?>(entry.Key, new JsonObject
                {
                    ["state"] = entry.Value.State, ["health"] = entry.Value.Health
                })));
            if (failure is not null)
                snapshot["error"] = JsonSerializer.SerializeToNode(failure);
            return snapshot;
        }

        private void Transition(string next)
        {
            phase = next;
            Save();
            Log("phase", detail: next);
            phaseChanged?.Invoke(identity, next);
        }

        private void Save() => files.WriteSnapshot(Snapshot());

        private void Log(string action, Slot? slot = null, string? detail = null, ProcessIdentity? process = null) =>
            files.Log(clock.GetUtcNow(), action, slot?.Id, detail, process);

        private void WriteDuringStop(Action write)
        {
            try { write(); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException)
            {
                journalFailed = true;
            }
        }
    }
}
