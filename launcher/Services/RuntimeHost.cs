using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using OperatorComplex.Runtime;

namespace OperatorComplex.Launcher.Services;

// Re-enter the published apphost without loading Avalonia or taking the welcome-window
// mutex. A private pipe binds the handshake to this child, not a shared port or an old file.
internal static class RuntimeHost
{
    internal static async Task<int> RunAsync(string profile, string seconds)
    {
        if (!OperatingSystem.IsLinux() || !Console.IsInputRedirected || !Console.IsOutputRedirected ||
            !int.TryParse(seconds, NumberStyles.None, CultureInfo.InvariantCulture, out var timeout) ||
            timeout is < 1 or > 3600 || profile is not ("desktop" or "simulation")) return 2;
        try
        {
            var folder = AppContext.BaseDirectory;
            var executable = DesktopBundle.Find(folder);
            if (executable is null) return (int)DesktopStartStatus.BundleMissing;
            var simulation = profile == "simulation";
            var request = RuntimeBundle.ReadRequest(folder, executable, simulation, timeout);
            if (request is null) return (int)DesktopStartStatus.InvalidDistribution;
            return (int)await SuperviseAsync(request, simulation, Console.In, Console.Out);
        }
        catch (Exception ex) when (ex is IOException or InvalidDataException or UnauthorizedAccessException or InvalidOperationException
            or JsonException or KeyNotFoundException or ArgumentException)
        {
            return (int)DesktopStartStatus.InvalidDistribution;
        }
    }

    internal static async Task<DesktopStartStatus> SuperviseAsync(
        RuntimeRequest request, bool simulation, TextReader input, TextWriter output, string? stateRoot = null)
    {
        using var lifetime = new CancellationTokenSource();
        var provider = new PackagedProvider(simulation);
        var manager = new RuntimeManager(stateRoot ?? RuntimeBundle.UserRoot,
            new Dictionary<string, IRuntimeProvider> { ["desktop"] = provider, ["simulation"] = provider })
            { InspectInterrupted = PackagedProvider.InspectInterrupted };
        Guid readyId = Guid.Empty;
        manager.PhaseChanged += (identity, phase) =>
        {
            if (phase is not ("checking" or "starting" or "ready")) return;
            if (phase == "ready") readyId = identity.LaunchId;
            try
            {
                output.WriteLine($"{phase} {identity.LaunchId:D}");
                output.Flush();
            }
            catch (IOException) { lifetime.Cancel(); }
        };
        // EOF before an explicit acknowledgement means that Launcher crashed or was cancelled.
        // Following acknowledgement, the manager owns the session until Qt exits.
        var acknowledgement = Task.Run(input.ReadLine);
        var session = manager.RunAsync(request, lifetime.Token);
        if (await Task.WhenAny(acknowledgement, session) == acknowledgement)
        {
            try
            {
                var response = await acknowledgement;
                if (readyId == Guid.Empty || response != $"accept {readyId:D}") lifetime.Cancel();
            }
            catch (IOException) { lifetime.Cancel(); }
        }
        var result = await session;
        if (result.Outcome == RuntimeOutcome.Existing || provider.ExitCode == 4)
            return DesktopStartStatus.AlreadyRunning;
        if (result.Outcome == RuntimeOutcome.RecoveryRequired) return DesktopStartStatus.RecoveryRequired;
        if (result.Outcome == RuntimeOutcome.Stopped && readyId != Guid.Empty) return DesktopStartStatus.Ready;
        if (provider.ExitCode == 5 && simulation) return DesktopStartStatus.SimulationFailed;
        return result.Error?.Code switch
        {
            "ready_timeout" => DesktopStartStatus.TimedOut,
            "session_io" => DesktopStartStatus.SessionUnavailable,
            "process_exit" => DesktopStartStatus.ExitedBeforeReady,
            "provider_failure" when simulation => DesktopStartStatus.SimulationFailed,
            "provider_failure" => DesktopStartStatus.StartFailed,
            "stop_timeout" or "ownership_unverified" => DesktopStartStatus.StopFailed,
            _ => DesktopStartStatus.InvalidDistribution
        };
    }

    internal static async Task<DesktopStartStatus> StartAsync(bool simulation, int timeout,
        Action<string, Guid> progress, CancellationToken token)
    {
        var info = new ProcessStartInfo(Environment.ProcessPath!)
        {
            UseShellExecute = false, RedirectStandardOutput = true, RedirectStandardInput = true,
            WorkingDirectory = AppContext.BaseDirectory
        };
        if (Path.GetFileNameWithoutExtension(info.FileName) == "dotnet")
            info.ArgumentList.Add(typeof(RuntimeHost).Assembly.Location);
        info.ArgumentList.Add("--runtime-host");
        info.ArgumentList.Add(simulation ? "simulation" : "desktop");
        info.ArgumentList.Add(timeout.ToString(CultureInfo.InvariantCulture));
        token.ThrowIfCancellationRequested();
        using var host = Process.Start(info) ?? throw new InvalidOperationException();
        using var handshake = CancellationTokenSource.CreateLinkedTokenSource(token);
        handshake.CancelAfter(TimeSpan.FromSeconds(timeout + 20));
        Guid current = Guid.Empty;
        try
        {
            while (await host.StandardOutput.ReadLineAsync(handshake.Token) is { } line)
            {
                var parts = line.Split(' ');
                if (parts.Length != 2 || !Guid.TryParseExact(parts[1], "D", out var id) || id == Guid.Empty ||
                    (current != Guid.Empty && current != id)) break;
                if (parts[0] == "checking" && current == Guid.Empty) current = id;
                else if (current == Guid.Empty || parts[0] is not ("starting" or "ready")) break;
                progress(parts[0], id);
                if (parts[0] != "ready") continue;
                handshake.Token.ThrowIfCancellationRequested();
                if (host.HasExited) break;
                await host.StandardInput.WriteLineAsync($"accept {id:D}");
                await host.StandardInput.FlushAsync();
                return DesktopStartStatus.Ready;
            }
        }
        catch (OperationCanceledException) when (handshake.IsCancellationRequested) { }
        catch (IOException) { }
        finally
        {
            try { host.StandardInput.Close(); } catch (IOException) { }
        }
        // Closing the input requests a cooperative stop. Do not kill the host while it
        // still needs to release its verified resource and record the shutdown.
        using var cleanup = new CancellationTokenSource(TimeSpan.FromSeconds(20));
        try { await host.WaitForExitAsync(cleanup.Token); }
        catch (OperationCanceledException) { return DesktopStartStatus.StopFailed; }
        token.ThrowIfCancellationRequested();
        if (handshake.IsCancellationRequested) return DesktopStartStatus.TimedOut;
        return Enum.IsDefined((DesktopStartStatus)host.ExitCode) && host.ExitCode != 0
            ? (DesktopStartStatus)host.ExitCode : DesktopStartStatus.StartFailed;
    }
}
