using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using OperatorComplex.Runtime;
using Xunit;

namespace RuntimeManagerTests;

public sealed class LifecycleTests
{
    [Theory]
    [InlineData("expired", true)]
    [InlineData("unknown", false)]
    [InlineData("live", false)]
    [InlineData("corrupt", false)]
    [InlineData("stale-generation", false)]
    public async Task RecoverOnlyAnInterruptedSessionWhoseOwnersHaveExited(string mode, bool resume)
    {
        using var rig = new Rig("desktop");
        var first = rig.Run();
        await rig.WaitForReady();
        var active = Path.Combine(rig.InstallationState, "active.json");
        var prior = await File.ReadAllBytesAsync(active);
        rig.Provider.Processes["desktop"].Exited = true;
        var outcome = await first.WaitAsync(Rig.Limit);
        Assert.Equal(RuntimeOutcome.Stopped, outcome.Outcome);
        var old = Path.Combine(rig.InstallationState, outcome.Session!.LaunchId.ToString("D"));
        await File.WriteAllBytesAsync(active, prior);
        if (mode == "corrupt")
            await File.AppendAllTextAsync(Path.Combine(old, "journal.jsonl"), "{");
        if (mode == "stale-generation")
            await File.WriteAllTextAsync(Path.Combine(rig.InstallationState, "generation"), "9");
        rig.NewProvider();
        var manager = new RuntimeManager(Path.GetDirectoryName(rig.InstallationState)!, rig.Providers)
        {
            InspectInterrupted = _ => mode switch
            {
                "unknown" => ProcessOwnership.Unverified,
                "live" => ProcessOwnership.Owned,
                _ => ProcessOwnership.Exited
            }
        };
        var run = manager.RunAsync(rig.Request());
        if (resume)
        {
            await rig.WaitForReady(2);
            rig.Provider.Processes["desktop"].Exited = true;
            Assert.Equal(RuntimeOutcome.Stopped, (await run.WaitAsync(Rig.Limit)).Outcome);
            Assert.Equal(prior, await File.ReadAllBytesAsync(Path.Combine(old, "recovered.json")));
        }
        else
        {
            Assert.Equal(RuntimeOutcome.RecoveryRequired, (await run.WaitAsync(Rig.Limit)).Outcome);
            Assert.Equal(prior, await File.ReadAllBytesAsync(active));
            Assert.Empty(rig.Provider.Processes);
        }
    }

    [Theory]
    [InlineData("desktop", "desktop", "")]
    [InlineData("simulation", "desktop,scene-runtime,simulation", "simulation,scene-runtime")]
    public async Task RequiredComponentsStartAndStopInDependencyOrder(string profile, string starts, string stops)
    {
        using var rig = new Rig(profile);
        var run = rig.Run();
        await rig.WaitForReady();
        rig.Provider.Processes["desktop"].Exited = true;
        Assert.Equal(RuntimeOutcome.Stopped, (await run.WaitAsync(Rig.Limit)).Outcome);
        Assert.Equal(starts, string.Join(",", rig.Provider.Started));
        Assert.Equal(stops, string.Join(",", rig.Provider.Stopped));
        Assert.All(rig.Provider.Processes.Values, process => Assert.True(process.Exited && process.Disposed));
    }

    [Fact]
    public async Task ConcurrentManagersCreateOneSessionAndRetryUsesNewIdentity()
    {
        using var rig = new Rig();
        var runs = Enumerable.Range(0, 8).Select(_ => Task.Run(() => rig.Run())).ToArray();
        await rig.WaitForReady();
        await Rig.Until(() => runs.Count(task => task.IsCompleted) == runs.Length - 1);
        rig.Provider.Processes["desktop"].Exited = true;
        var results = await Task.WhenAll(runs).WaitAsync(Rig.Limit);
        Assert.Single(results, item => item.Outcome == RuntimeOutcome.Stopped);
        Assert.Equal(7, results.Count(item => item.Outcome == RuntimeOutcome.Existing));
        Assert.Single(rig.Provider.Started);

        var first = results.Single(result => result.Outcome == RuntimeOutcome.Stopped).Session!;
        rig.NewProvider();
        using var stop = new CancellationTokenSource();
        var retry = rig.Run(stop.Token);
        await rig.WaitForReady(first.Generation + 1);
        stop.Cancel();
        var second = (await retry.WaitAsync(Rig.Limit)).Session!;
        Assert.Equal(first.Generation + 1, second.Generation);
        Assert.Equal(first.InstallationId, second.InstallationId);
        Assert.NotEqual(first.LaunchId, second.LaunchId);
    }

    [Fact]
    public async Task ForeignStaleMalformedAndHealthReportsCannotMakeDesktopReady()
    {
        using var rig = new Rig();
        rig.Provider.AutoReady = false;
        using var stop = new CancellationTokenSource();
        var run = rig.Run(stop.Token);
        var desktop = await rig.Process("desktop");
        desktop.Report(desktop.Event("ready", 1, launchId: Guid.NewGuid()));
        desktop.Report(desktop.Event("ready", 1, generation: desktop.Owner.Session.Generation + 1));
        desktop.Report(desktop.Event("ready", 1, component: "simulation"));
        desktop.Report(desktop.Event("ready", 1).Replace("\"event\":", "\"event\":\"ready\",\"event\":"));
        desktop.Report(desktop.Event("health", 2));
        desktop.Report(desktop.Event("ready", 1));
        await Rig.Until(() => desktop.ReadCount >= 2 && desktop.Reports.IsEmpty);
        Assert.DoesNotContain("ready", rig.Phases());
        desktop.Report(desktop.Event("ready", 3));
        await rig.WaitForReady();
        stop.Cancel();
        Assert.Equal(RuntimeOutcome.Cancelled, (await run.WaitAsync(Rig.Limit)).Outcome);
    }

    [Fact]
    public async Task CancellationWinsWhenReadyArrivesInSameRead()
    {
        using var rig = new Rig();
        using var stop = new CancellationTokenSource();
        rig.Provider.OnRead = stop.Cancel;
        var result = await rig.Run(stop.Token).WaitAsync(Rig.Limit);
        Assert.Equal(RuntimeOutcome.Cancelled, result.Outcome);
        Assert.DoesNotContain("ready", rig.Phases());
        Assert.Equal(new[] { "desktop" }, rig.Provider.Stopped.ToArray());
    }

    [Fact]
    public async Task CancellationDuringHandoffStillReleasesTheNewlyOwnedProcess()
    {
        using var rig = new Rig();
        using var stop = new CancellationTokenSource();
        rig.Provider.OnStart = stop.Cancel;
        var result = await rig.Run(stop.Token).WaitAsync(Rig.Limit);
        Assert.Equal(RuntimeOutcome.Cancelled, result.Outcome);
        Assert.DoesNotContain("ready", rig.Phases());
        Assert.Equal(new[] { "desktop" }, rig.Provider.Stopped.ToArray());
    }

    [Fact]
    public async Task ReadyAtDeadlineCannotCommit()
    {
        using var rig = new Rig();
        var clock = new TestClock();
        rig.Provider.OnRead = () => clock.Advance(TimeSpan.FromSeconds(2));
        var result = await rig.Run(clock: clock).WaitAsync(Rig.Limit);
        Assert.Equal("ready_timeout", result.Error!.Code);
        Assert.DoesNotContain("ready", rig.Phases());
        Assert.Equal(new[] { "desktop" }, rig.Provider.Stopped.ToArray());
    }

    [Fact]
    public async Task DesktopExitDuringReadyReadCannotCommit()
    {
        using var rig = new Rig();
        rig.Provider.OnRead = () => rig.Provider.Processes["desktop"].Exited = true;
        var result = await rig.Run().WaitAsync(Rig.Limit);
        Assert.Equal("process_exit", result.Error!.Code);
        Assert.DoesNotContain("ready", rig.Phases());
        Assert.Empty(rig.Provider.Stopped);
    }

    [Theory]
    [InlineData("check", "provider_failure", "")]
    [InlineData("start", "provider_failure", "scene-runtime,desktop")]
    [InlineData("observe", "provider_failure", "simulation,scene-runtime,desktop")]
    [InlineData("unhealthy", "component_unhealthy", "simulation,scene-runtime,desktop")]
    public async Task PartialFailureRollsBackOnlyAllocatedResources(string step, string code, string stops)
    {
        using var rig = new Rig("simulation");
        rig.Provider.FailStep = step;
        var result = await rig.Run().WaitAsync(Rig.Limit);
        Assert.Equal(RuntimeOutcome.Failed, result.Outcome);
        Assert.Equal(code, result.Error!.Code);
        Assert.DoesNotContain("ready", rig.Phases());
        Assert.Equal(stops, string.Join(",", rig.Provider.Stopped));
        Assert.False(File.Exists(Path.Combine(rig.InstallationState, "active.json")));
    }

    [Fact]
    public async Task MissingSimulationProviderAllowsExplicitDesktopFallback()
    {
        using var rig = new Rig("simulation");
        rig.Providers.Remove("simulation");
        var missing = await rig.Run().WaitAsync(Rig.Limit);
        Assert.Equal("provider_unavailable", missing.Error!.Code);
        Assert.Empty(rig.Provider.Started);
        rig.Configuration["profile"] = "desktop";
        using var stop = new CancellationTokenSource();
        var fallback = rig.Run(stop.Token);
        await rig.WaitForReady(2);
        stop.Cancel();
        Assert.Equal(RuntimeOutcome.Cancelled, (await fallback.WaitAsync(Rig.Limit)).Outcome);
        Assert.Equal(new[] { "desktop" }, rig.Provider.Started.ToArray());
    }

    [Fact]
    public async Task OptionalProviderStartsAfterProfileReadyAndMayBecomeReadyLater()
    {
        using var rig = new Rig();
        rig.Configuration["enabled_optional_components"] = new JsonArray("report-viewer");
        rig.Provider.AutoReady = false;
        using var stop = new CancellationTokenSource();
        var run = rig.Run(stop.Token);
        var desktop = await rig.Process("desktop");
        desktop.Report(desktop.Event("ready", 1));
        var optional = await rig.Process("report-viewer");
        Assert.Contains("ready", rig.Phases());
        optional.Report(optional.Event("ready", 1));
        await Rig.Until(() => rig.Snapshot()?["components"]?["report-viewer"]?["state"]?.ToString() == "ready");
        stop.Cancel();
        Assert.Equal(RuntimeOutcome.Cancelled, (await run.WaitAsync(Rig.Limit)).Outcome);
        Assert.Equal(new[] { "report-viewer", "desktop" }, rig.Provider.Stopped.ToArray());
    }

    [Fact]
    public async Task UnhealthyOptionalProviderStopsWithoutEndingDesktop()
    {
        using var rig = new Rig();
        rig.Configuration["enabled_optional_components"] = new JsonArray("report-viewer");
        using var stop = new CancellationTokenSource();
        var run = rig.Run(stop.Token);
        var viewer = await rig.Process("report-viewer");
        await Rig.Until(() => rig.Snapshot()?["components"]?["report-viewer"]?["state"]?.ToString() == "ready");
        viewer.Report(viewer.Event("health", 2, health: "unhealthy"));
        await Rig.Until(() => rig.Snapshot()?["components"]?["report-viewer"]?["state"]?.ToString() == "failed");
        Assert.Equal("ready", rig.Snapshot()!["phase"]!.ToString());
        Assert.Equal(new[] { "report-viewer" }, rig.Provider.Stopped.ToArray());
        Assert.False(run.IsCompleted);
        stop.Cancel();
        Assert.Equal(RuntimeOutcome.Cancelled, (await run.WaitAsync(Rig.Limit)).Outcome);
        Assert.Equal(new[] { "report-viewer", "desktop" }, rig.Provider.Stopped.ToArray());
    }

    [Fact]
    public async Task UnresolvedSessionPreventsRestartEvenAfterLeaseRelease()
    {
        using var rig = new Rig();
        using var stop = new CancellationTokenSource();
        var run = rig.Run(stop.Token);
        await rig.WaitForReady();
        var active = Path.Combine(rig.InstallationState, "active.json");
        var previous = File.ReadAllText(active);
        stop.Cancel();
        Assert.Equal(RuntimeOutcome.Cancelled, (await run.WaitAsync(Rig.Limit)).Outcome);
        File.WriteAllText(active, previous);
        rig.NewProvider();
        Assert.Equal(RuntimeOutcome.RecoveryRequired, (await rig.Run().WaitAsync(Rig.Limit)).Outcome);
        Assert.Empty(rig.Provider.Started);
        Assert.Equal(previous, File.ReadAllText(active));
    }

    [Fact]
    public async Task ReissuedPidPreventsBothGracefulAndForcedStopAndLeavesRecoveryRecord()
    {
        using var rig = new Rig();
        using var stop = new CancellationTokenSource();
        var run = rig.Run(stop.Token);
        await rig.WaitForReady();
        var desktop = rig.Provider.Processes["desktop"];
        desktop.Identity = desktop.Identity with { CreatedAt = desktop.Identity.CreatedAt.AddSeconds(1) };
        stop.Cancel();
        var result = await run.WaitAsync(Rig.Limit);
        Assert.Equal(RuntimeOutcome.RecoveryRequired, result.Outcome);
        Assert.Equal("ownership_unverified", result.Error!.Code);
        Assert.False(desktop.Exited);
        Assert.Empty(rig.Provider.Stopped);
        Assert.Equal(RuntimeOutcome.RecoveryRequired, (await rig.Run().WaitAsync(Rig.Limit)).Outcome);
    }

    [Theory]
    [InlineData(false, RuntimeOutcome.Cancelled)]
    [InlineData(true, RuntimeOutcome.RecoveryRequired)]
    public async Task ForceChecksIdentityAgainAfterGracefulTimeout(bool replace, RuntimeOutcome outcome)
    {
        using var rig = new Rig();
        using var stop = new CancellationTokenSource();
        var run = rig.Run(stop.Token);
        await rig.WaitForReady();
        var desktop = rig.Provider.Processes["desktop"];
        desktop.IgnoreGraceful = true;
        if (replace)
            desktop.OnGraceful = () => desktop.Identity = desktop.Identity with { CreatedAt = desktop.Identity.CreatedAt.AddSeconds(1) };
        stop.Cancel();
        Assert.Equal(outcome, (await run.WaitAsync(Rig.Limit)).Outcome);
        Assert.Equal(!replace, desktop.Forced);
        Assert.Equal(!replace, desktop.Exited);
    }

    [Fact]
    public async Task FailedGracefulRequestStillWaitsBeforeForcingAnOwnedProcess()
    {
        using var rig = new Rig();
        using var stop = new CancellationTokenSource();
        var run = rig.Run(stop.Token);
        await rig.WaitForReady();
        var desktop = rig.Provider.Processes["desktop"];
        desktop.IgnoreGraceful = true;
        var graceful = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        desktop.OnGraceful = () =>
        {
            graceful.SetResult();
            throw new InvalidOperationException();
        };
        stop.Cancel();
        await graceful.Task.WaitAsync(Rig.Limit);
        Assert.False(desktop.Forced);
        Assert.Equal(RuntimeOutcome.Cancelled, (await run.WaitAsync(Rig.Limit)).Outcome);
        Assert.True(desktop.Forced);
    }

    [Fact]
    public async Task RequiredComponentUnhealthyAfterReadyStopsTheProfile()
    {
        using var rig = new Rig("simulation");
        var run = rig.Run();
        await rig.WaitForReady();
        var simulation = rig.Provider.Processes["simulation"];
        simulation.Report(simulation.Event("health", 2, health: "unhealthy"));
        var result = await run.WaitAsync(Rig.Limit);
        Assert.Equal("component_unhealthy", result.Error!.Code);
        Assert.Equal(new[] { "simulation", "scene-runtime", "desktop" }, rig.Provider.Stopped.ToArray());
    }

    [Fact]
    public async Task ChangedAssetFailsBeforeAnyProviderStarts()
    {
        using var rig = new Rig("simulation");
        File.WriteAllText(Path.Combine(rig.Root, "simulation", "worlds", "tutorial.sdf"), "changed");
        var result = await rig.Run().WaitAsync(Rig.Limit);
        Assert.Equal("integrity_mismatch", result.Error!.Code);
        Assert.Empty(rig.Provider.Started);
    }

    [Fact]
    public async Task DuplicateManifestKeyFailsBeforeAcquiringResources()
    {
        using var rig = new Rig();
        var request = rig.Request();
        request = request with { Configuration = request.Configuration.Replace("\"profile\":", "\"profile\":\"desktop\",\"profile\":") };
        var result = await rig.Manager().RunAsync(request).WaitAsync(Rig.Limit);
        Assert.Equal("invalid_document", result.Error!.Code);
        Assert.Empty(rig.Provider.Started);
    }
}

internal sealed class TestClock : TimeProvider
{
    private long offset;
    public override long GetTimestamp() => base.GetTimestamp() + Interlocked.Read(ref offset);
    internal void Advance(TimeSpan span) => Interlocked.Add(ref offset, (long)(span.TotalSeconds * TimestampFrequency));
}

internal sealed class Rig : IDisposable
{
    internal static readonly TimeSpan Limit = TimeSpan.FromSeconds(10);
    private readonly DirectoryInfo directory = Directory.CreateTempSubdirectory("runtime-tests-");
    private readonly JsonObject documents;

    internal Rig(string profile = "desktop")
    {
        documents = JsonNode.Parse(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, profile + ".json")))!.AsObject();
        Configuration["ready_timeout_seconds"] = 2;
        Configuration["stop_timeout_seconds"] = 1;
        foreach (var entry in documents["distribution"]!["components"]!.AsObject())
        {
            foreach (var asset in entry.Value!["resources"]!.AsArray().Prepend(entry.Value["entrypoint"]))
            {
                var path = Path.Combine(Root, asset!["path"]!.GetValue<string>());
                Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                File.WriteAllText(path, entry.Key);
                asset["sha256"] = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(path))).ToLowerInvariant();
            }
        }
        NewProvider();
    }

    internal string Root => Path.Combine(directory.FullName, "installed");
    private string State => Path.Combine(directory.FullName, "state");
    internal JsonNode Configuration => documents["configuration"]!;
    internal string InstallationState => Path.Combine(State, Configuration["installation_id"]!.GetValue<string>());
    internal Dictionary<string, IRuntimeProvider> Providers { get; } = new();
    internal TestProvider Provider { get; private set; } = null!;

    internal void NewProvider()
    {
        Provider = new();
        foreach (var entry in documents["distribution"]!["components"]!.AsObject())
            Providers[entry.Key] = Provider;
    }

    internal RuntimeRequest Request() => new(documents["distribution"]!.ToJsonString(),
        documents["installation"]!.ToJsonString(), Configuration.ToJsonString(), Root);

    internal RuntimeManager Manager(TimeProvider? clock = null) => new(State, Providers, clock);

    internal Task<RuntimeResult> Run(CancellationToken cancellationToken = default, TimeProvider? clock = null) =>
        Manager(clock).RunAsync(Request(), cancellationToken);

    internal JsonNode? Snapshot(long generation = 1) =>
        Records("session.json").SingleOrDefault(record => record["generation"]!.GetValue<long>() == generation);

    internal IEnumerable<string> Phases() => Records("journal.jsonl").Where(record => record["action"]!.ToString() == "phase")
        .Select(record => record["detail"]!.ToString());

    private IEnumerable<JsonNode> Records(string filename)
    {
        if (!Directory.Exists(InstallationState))
            return [];
        return Directory.EnumerateFiles(InstallationState, filename, SearchOption.AllDirectories)
            .SelectMany(file =>
            {
                using var reader = new StreamReader(new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete));
                var lines = reader.ReadToEnd().Split('\n', StringSplitOptions.RemoveEmptyEntries);
                return lines.Select(line => JsonNode.Parse(line)!).ToArray();
            }).ToArray();
    }

    internal Task WaitForReady(long generation = 1) => Until(() => Snapshot(generation)?["phase"]?.ToString() == "ready");

    internal async Task<TestProcess> Process(string component)
    {
        await Until(() => Provider.Processes.ContainsKey(component));
        return Provider.Processes[component];
    }

    internal static async Task Until(Func<bool> condition)
    {
        using var timeout = new CancellationTokenSource(Limit);
        while (!condition())
            await Task.Delay(10, timeout.Token);
    }

    public void Dispose() => directory.Delete(recursive: true);
}

internal sealed class TestProvider : IRuntimeProvider
{
    internal bool AutoReady = true;
    internal Action? OnStart;
    internal Action? OnRead;
    internal string? FailStep;
    internal ConcurrentDictionary<string, TestProcess> Processes { get; } = new();
    internal ConcurrentQueue<string> Started { get; } = new();
    internal ConcurrentQueue<string> Stopped { get; } = new();

    public ValueTask CheckAsync(ComponentLaunch launch, string target, CancellationToken cancellationToken)
    {
        if (launch.Component == "simulation" && FailStep == "check")
            throw new InvalidOperationException();
        return ValueTask.CompletedTask;
    }

    public ValueTask<IRuntimeProcess> StartAsync(ComponentLaunch launch, CancellationToken cancellationToken)
    {
        if (launch.Component == "simulation" && FailStep == "start")
            throw new InvalidOperationException();
        var process = new TestProcess(launch, Stopped, OnRead, launch.Component == "simulation" && FailStep == "observe");
        if (AutoReady)
            process.Report(process.Event("ready", 1));
        if (launch.Component == "simulation" && FailStep == "unhealthy")
            process.Report(process.Event("health", 2, health: "unhealthy"));
        Started.Enqueue(launch.Component);
        Processes[launch.Component] = process;
        OnStart?.Invoke();
        return ValueTask.FromResult<IRuntimeProcess>(process);
    }
}

internal sealed class TestProcess(ComponentLaunch owner, ConcurrentQueue<string> stopped, Action? onRead, bool failRead) : IRuntimeProcess
{
    public ComponentLaunch Owner => owner;
    public ProcessIdentity Identity { get; set; } = new(Random.Shared.Next(1, int.MaxValue), DateTimeOffset.UtcNow);
    internal volatile bool Exited;
    internal bool Disposed;
    internal bool Forced;
    internal bool IgnoreGraceful;
    internal Action? OnGraceful;
    internal int ReadCount;
    internal ConcurrentQueue<RuntimeReport> Reports { get; } = new();

    public ProcessOwnership Probe(ProcessIdentity expected) => Identity != expected ? ProcessOwnership.Unverified
        : Exited ? ProcessOwnership.Exited : ProcessOwnership.Owned;

    public ValueTask RequestStopAsync(ProcessIdentity expected, CancellationToken cancellationToken)
    {
        Assert.Equal(ProcessOwnership.Owned, Probe(expected));
        if (!IgnoreGraceful)
        {
            stopped.Enqueue(owner.Component);
            Exited = true;
        }
        OnGraceful?.Invoke();
        return ValueTask.CompletedTask;
    }

    public ValueTask ForceStopAsync(ProcessIdentity expected, CancellationToken cancellationToken)
    {
        Assert.Equal(ProcessOwnership.Owned, Probe(expected));
        Forced = true;
        Exited = true;
        return ValueTask.CompletedTask;
    }

    public IReadOnlyList<RuntimeReport> ReadReports()
    {
        if (failRead)
            throw new InvalidOperationException();
        Interlocked.Increment(ref ReadCount);
        onRead?.Invoke();
        var batch = new List<RuntimeReport>();
        while (Reports.TryDequeue(out var report))
            batch.Add(report);
        return batch;
    }

    internal void Report(string json) => Reports.Enqueue(new(json));

    internal string Event(string kind, long sequence, Guid? launchId = null, long? generation = null,
        string? component = null, string health = "healthy") => JsonSerializer.Serialize(new
        {
            schema_version = 1, installation_id = owner.Session.InstallationId, launch_id = launchId ?? owner.Session.LaunchId,
            generation = generation ?? owner.Session.Generation, sequence, component = component ?? owner.Component,
            @event = kind, health
        });

    public void Dispose() => Disposed = true;
}
