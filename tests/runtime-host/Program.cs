using System.Diagnostics;
using System.Text.Json;
using System.Text.Json.Nodes;
using OperatorComplex.Runtime;

if (args.Length != 4)
    return 2;

var input = JsonNode.Parse(File.ReadAllText(args[0]))!;
var report = new LocalFixtureProvider(args[3]);
var providers = ((JsonObject)input["distribution"]!["components"]!).ToDictionary(
    entry => entry.Key, _ => (IRuntimeProvider)report);
var manager = new RuntimeManager(args[2], providers);
using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(40));
var result = await manager.RunAsync(new RuntimeRequest(input["distribution"]!.ToJsonString(),
    input["installation"]!.ToJsonString(), input["configuration"]!.ToJsonString(), args[1]), timeout.Token);
Console.WriteLine(JsonSerializer.Serialize(new { outcome = result.Outcome.ToString(), result.Session, result.Error }));
return result.Outcome is RuntimeOutcome.Stopped or RuntimeOutcome.Existing ? 0 : 1;

internal sealed class LocalFixtureProvider(string python) : IRuntimeProvider
{
    public ValueTask CheckAsync(ComponentLaunch launch, string target, CancellationToken cancellationToken)
    {
        if (target != "Linux-x64" || !OperatingSystem.IsLinux()
            || System.Runtime.InteropServices.RuntimeInformation.ProcessArchitecture != System.Runtime.InteropServices.Architecture.X64)
            throw new PlatformNotSupportedException();
        return ValueTask.CompletedTask;
    }

    public ValueTask<IRuntimeProcess> StartAsync(ComponentLaunch launch, CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var channel = Path.Combine(launch.SessionDirectory, "observations", launch.Component);
        var mode = UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute;
        if (!OperatingSystem.IsLinux())
            throw new PlatformNotSupportedException();
        Directory.CreateDirectory(Path.GetDirectoryName(channel)!, mode);
        Directory.CreateDirectory(channel, mode);
        var start = new ProcessStartInfo(python) { UseShellExecute = false };
        foreach (var argument in new[] { launch.Entrypoint, launch.Component, launch.SessionDirectory,
            launch.Session.InstallationId.ToString("D"), launch.Session.LaunchId.ToString("D"),
            launch.Session.Generation.ToString(System.Globalization.CultureInfo.InvariantCulture) })
            start.ArgumentList.Add(argument);
        start.Environment["XDG_DATA_HOME"] = Path.Combine(launch.SessionDirectory, "desktop-data");
        start.Environment["XDG_CONFIG_HOME"] = Path.Combine(launch.SessionDirectory, "desktop-config");
        return ValueTask.FromResult<IRuntimeProcess>(new LocalFixtureProcess(launch, channel,
            Process.Start(start) ?? throw new InvalidOperationException("Failed to start test component")));
    }
}

internal sealed class LocalFixtureProcess(ComponentLaunch owner, string channel, Process process) : IRuntimeProcess
{
    private readonly HashSet<string> consumed = new(StringComparer.Ordinal);
    public ComponentLaunch Owner => owner;
    public ProcessIdentity Identity { get; } = new(process.Id, process.StartTime.ToUniversalTime());

    public ProcessOwnership Probe(ProcessIdentity expected)
    {
        if (Identity != expected)
            return ProcessOwnership.Unverified;
        if (process.HasExited)
            return ProcessOwnership.Exited;
        try
        {
            using var current = Process.GetProcessById(expected.Pid);
            return current.StartTime.ToUniversalTime() == expected.CreatedAt
                ? ProcessOwnership.Owned : ProcessOwnership.Unverified;
        }
        catch (Exception error) when (error is ArgumentException or InvalidOperationException)
        {
            return process.HasExited ? ProcessOwnership.Exited : ProcessOwnership.Unverified;
        }
    }

    public ValueTask RequestStopAsync(ProcessIdentity expected, CancellationToken cancellationToken)
    {
        // The supervised test child reads only its own stop_requested file.
        cancellationToken.ThrowIfCancellationRequested();
        return ValueTask.CompletedTask;
    }

    public ValueTask ForceStopAsync(ProcessIdentity expected, CancellationToken cancellationToken) =>
        throw new NotSupportedException("The process fixture implements cooperative shutdown only");

    public IReadOnlyList<RuntimeReport> ReadReports()
    {
        if (Owner.Component == "desktop")
        {
            var path = Path.Combine(channel, "ready.json");
            return File.Exists(path) && consumed.Add(path) ? [new(File.ReadAllText(path), LegacyDesktopReady: true)] : [];
        }
        return Directory.EnumerateFiles(channel, "*.json")
            .Where(file => long.TryParse(Path.GetFileNameWithoutExtension(file), out _))
            .OrderBy(file => long.Parse(Path.GetFileNameWithoutExtension(file)))
            .Where(consumed.Add).Select(file => new RuntimeReport(File.ReadAllText(file))).ToArray();
    }

    public void Dispose() => process.Dispose();
}
