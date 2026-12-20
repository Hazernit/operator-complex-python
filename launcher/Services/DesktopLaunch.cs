using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Runtime.CompilerServices;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

[assembly: InternalsVisibleTo("OperatorComplex.Launcher.Tests")]

namespace OperatorComplex.Launcher.Services;

internal sealed record DesktopLaunchOptions(string? Executable, IReadOnlyList<string> Arguments, TimeSpan ReadyTimeout)
{
    internal static DesktopLaunchOptions Parse(string[] args)
    {
        string? executable = null;
        var arguments = new List<string>();
        var seconds = 60;
        var hasTimeout = false;
        for (var index = 0; index < args.Length; index += 2)
        {
            if (index + 1 == args.Length) throw new ArgumentException("У параметра запуска Launcher нет значения.");
            var value = args[index + 1];
            switch (args[index])
            {
                case "--desktop-executable" when executable is null:
                    executable = value;
                    break;
                case "--desktop-arg":
                    arguments.Add(value);
                    break;
                case "--desktop-ready-timeout-seconds" when !hasTimeout:
                    hasTimeout = true;
                    if (!int.TryParse(value, NumberStyles.None, CultureInfo.InvariantCulture, out seconds) || seconds < 1)
                        throw new ArgumentException("Таймаут готовности задаётся целым числом секунд больше нуля.");
                    break;
                default:
                    throw new ArgumentException("Неизвестный или повторяющийся параметр запуска Launcher.");
            }
        }

        if (executable is null ? arguments.Count != 0 : !DesktopBundle.IsLocalAbsolutePath(executable))
            throw new ArgumentException("Укажите абсолютный локальный путь через --desktop-executable.");
        return new(executable, arguments.AsReadOnly(), TimeSpan.FromSeconds(seconds));
    }
}

public enum DesktopStartStatus
{
    Ready,
    ExecutableMissing,
    BundleMissing,
    AlreadyRunning,
    StartFailed,
    ExitedBeforeReady,
    TimedOut,
    StopFailed,
    SimulationUnavailable,
    SimulationFailed,
    InvalidDistribution,
    RecoveryRequired,
    SessionUnavailable,
}

internal sealed class DesktopLaunch(DesktopLaunchOptions options, string? launcherDirectory = null)
{
    // Interactive Desktop returns this code when another window owns its local session.
    private const int DesktopAlreadyRunningExitCode = 4;
    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(50);
    private bool _stopFailed;

    internal Task<DesktopStartStatus> StartAsync(CancellationToken cancellationToken) =>
        Task.Run(() => StartCoreAsync(cancellationToken), cancellationToken);

    private async Task<DesktopStartStatus> StartCoreAsync(CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        if (_stopFailed) return DesktopStartStatus.StopFailed;
        DirectoryInfo? directory = null;
        using var process = new Process();
        var started = false;
        var handedOff = false;
        var result = DesktopStartStatus.StartFailed;
        try
        {
            var executable = options.Executable ?? DesktopBundle.Find(launcherDirectory ?? AppContext.BaseDirectory);
            if (executable is null) return DesktopStartStatus.BundleMissing;
            if (!File.Exists(executable)) return DesktopStartStatus.ExecutableMissing;

            directory = Directory.CreateTempSubdirectory("operator-complex-ready-");
            var id = Guid.NewGuid();
            var readyFile = Path.Combine(directory.FullName, "ready.json");
            process.StartInfo = new ProcessStartInfo
            {
                FileName = executable,
                WorkingDirectory = Path.GetDirectoryName(executable)!,
                UseShellExecute = false,
            };
            foreach (var argument in options.Arguments) process.StartInfo.ArgumentList.Add(argument);
            // An inherited shell setting must never silently turn a direct Desktop launch into Simulation.
            process.StartInfo.Environment.Remove("OPERATOR_LAUNCH_PROFILE");
            process.StartInfo.ArgumentList.Add("--launcher-ready-file");
            process.StartInfo.ArgumentList.Add(readyFile);
            process.StartInfo.ArgumentList.Add("--launcher-launch-id");
            process.StartInfo.ArgumentList.Add(id.ToString("D"));

            cancellationToken.ThrowIfCancellationRequested();
            started = process.Start();
            if (started)
            {
                result = await WaitForReadyAsync(readyFile, id, () => process.HasExited, options.ReadyTimeout, cancellationToken);
                handedOff = result == DesktopStartStatus.Ready;
                if (result == DesktopStartStatus.ExitedBeforeReady && process.ExitCode == DesktopAlreadyRunningExitCode)
                    result = DesktopStartStatus.AlreadyRunning;
            }
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            // The owned process is stopped below before the attempt can be retried.
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or Win32Exception
            or InvalidOperationException or ArgumentException or NotSupportedException)
        {
            result = DesktopStartStatus.StartFailed;
        }
        finally
        {
            if (started && !handedOff)
            {
                _stopFailed = !await StopOwnedProcessAsync(process);
            }

            try
            {
                directory?.Delete(recursive: true);
            }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException)
            {
                // A failed cleanup must not start a second Desktop after a handoff.
            }
        }

        if (_stopFailed) return DesktopStartStatus.StopFailed;
        if (!handedOff) cancellationToken.ThrowIfCancellationRequested();
        return result;
    }

    internal static async Task<DesktopStartStatus> WaitForReadyAsync(
        string path, Guid launchId, Func<bool> hasExited, TimeSpan timeout, CancellationToken cancellationToken)
    {
        var clock = Stopwatch.StartNew();
        while (true)
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (hasExited()) return DesktopStartStatus.ExitedBeforeReady;
            if (clock.Elapsed >= timeout) return DesktopStartStatus.TimedOut;
            if (MatchesReadyFile(path, launchId))
            {
                if (hasExited()) return DesktopStartStatus.ExitedBeforeReady;
                cancellationToken.ThrowIfCancellationRequested();
                return clock.Elapsed < timeout ? DesktopStartStatus.Ready : DesktopStartStatus.TimedOut;
            }

            var remaining = timeout - clock.Elapsed;
            if (remaining > TimeSpan.Zero)
                await Task.Delay(remaining < PollInterval ? remaining : PollInterval, cancellationToken);
        }
    }

    internal static bool MatchesReadyFile(string path, Guid launchId)
    {
        try
        {
            using var stream = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
            if (stream.Length is 0 or > 1024) return false;
            using var json = JsonDocument.Parse(stream);
            var root = json.RootElement;
            return root.ValueKind == JsonValueKind.Object
                && root.TryGetProperty("schema_version", out var version)
                && version.ValueKind == JsonValueKind.Number && version.TryGetInt32(out var number) && number == 1
                && root.TryGetProperty("event", out var @event) && @event.ValueKind == JsonValueKind.String
                && @event.ValueEquals("ready")
                && root.TryGetProperty("launch_id", out var id) && id.ValueKind == JsonValueKind.String
                && Guid.TryParseExact(id.GetString(), "D", out var parsed) && parsed == launchId;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or JsonException)
        {
            return false;
        }
    }

    private static async Task<bool> StopOwnedProcessAsync(Process process)
    {
        if (process.HasExited) return true;
        try
        {
            process.Kill(entireProcessTree: true);
            using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            await process.WaitForExitAsync(deadline.Token);
            return true;
        }
        catch (Exception error) when (error is Win32Exception or InvalidOperationException
            or OperationCanceledException or AggregateException or NotSupportedException)
        {
            return process.HasExited;
        }
    }
}
