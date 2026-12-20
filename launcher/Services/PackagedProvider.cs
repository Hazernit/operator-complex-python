using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using OperatorComplex.Runtime;

namespace OperatorComplex.Launcher.Services;

// One Qt process owns the session, including its optional Gazebo lesson. Qt publishes
// ready v1 for Simulation only after a real sample, then lets the operator switch to Mock.
internal sealed class PackagedProvider(bool simulation) : IRuntimeProvider
{
    private SessionProcess? desktop;
    internal int? ExitCode { get; private set; }

    internal static ProcessOwnership InspectInterrupted(ProcessIdentity expected)
    {
        try
        {
            using var current = Process.GetProcessById(expected.Pid);
            if (current.HasExited) return ProcessOwnership.Exited;
            return current.StartTime.ToUniversalTime() == expected.CreatedAt
                ? ProcessOwnership.Owned : ProcessOwnership.Unverified;
        }
        catch (ArgumentException) { return ProcessOwnership.Exited; }
        catch (Exception error) when (error is InvalidOperationException or System.ComponentModel.Win32Exception)
        {
            return ProcessOwnership.Unverified;
        }
    }

    public ValueTask CheckAsync(ComponentLaunch launch, string target, CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        if (target != "Linux-x64" || !OperatingSystem.IsLinux())
            throw new PlatformNotSupportedException();
        if (launch.Component == "desktop" && simulation && RuntimeBundle.MissingRequirement(launch.Entrypoint) != null)
            throw new InvalidOperationException("Simulation dependencies unavailable");
        return ValueTask.CompletedTask;
    }

    public ValueTask<IRuntimeProcess> StartAsync(ComponentLaunch launch, CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        if (launch.Component == "simulation")
        {
            // The component is hosted by Desktop. It shares the verified process handle and
            // does not acquire a second copy of the scene or own any external Gazebo process.
            if (!simulation || desktop is null || desktop.Owner.Session != launch.Session || !desktop.ReadyPublished)
                throw new InvalidOperationException("No matching Qt session");
            return ValueTask.FromResult<IRuntimeProcess>(new SessionProcess(launch, desktop.Process, this, true));
        }
        if (launch.Component != "desktop" || desktop != null) throw new InvalidOperationException();
        var info = new ProcessStartInfo(launch.Entrypoint)
        {
            WorkingDirectory = Path.GetDirectoryName(launch.Entrypoint)!,
            UseShellExecute = false,
            RedirectStandardInput = true,
            RedirectStandardOutput = true
        };
        info.ArgumentList.Add("--launcher-ready-file");
        info.ArgumentList.Add(Path.Combine(launch.SessionDirectory, "ready.json"));
        info.ArgumentList.Add("--launcher-launch-id");
        info.ArgumentList.Add(launch.Session.LaunchId.ToString("D"));
        if (simulation) info.Environment["OPERATOR_LAUNCH_PROFILE"] = "simulation";
        else info.Environment.Remove("OPERATOR_LAUNCH_PROFILE");
        var process = Process.Start(info) ?? throw new InvalidOperationException();
        try
        {
            process.StandardInput.Close();
            // The independent host uses stdout for a bounded, typed handshake with Launcher.
            // Never relay the child's output into this protocol or the diagnostics.
            _ = process.StandardOutput.BaseStream.CopyToAsync(Stream.Null);
            desktop = new SessionProcess(launch, process, this, false);
            return ValueTask.FromResult<IRuntimeProcess>(desktop);
        }
        catch
        {
            try
            {
                if (!process.HasExited) process.Kill(entireProcessTree: true);
                process.WaitForExit(5000);
                if (process.HasExited) ExitCode = process.ExitCode;
            }
            finally { process.Dispose(); }
            throw;
        }
    }

    private sealed class SessionProcess(
        ComponentLaunch owner, Process process, PackagedProvider provider, bool attached) : IRuntimeProcess
    {
        public ComponentLaunch Owner => owner;
        internal Process Process => process;
        public ProcessIdentity Identity { get; } = new(process.Id, process.StartTime.ToUniversalTime());
        internal bool ReadyPublished { get; private set; }

        public ProcessOwnership Probe(ProcessIdentity expected)
        {
            if (expected != Identity) return ProcessOwnership.Unverified;
            if (process.HasExited)
            {
                provider.ExitCode = process.ExitCode;
                return ProcessOwnership.Exited;
            }
            return process.StartTime.ToUniversalTime() == expected.CreatedAt
                ? ProcessOwnership.Owned : ProcessOwnership.Unverified;
        }

        public ValueTask RequestStopAsync(ProcessIdentity expected, CancellationToken token)
        {
            token.ThrowIfCancellationRequested();
            if (Probe(expected) == ProcessOwnership.Owned)
                File.WriteAllText(Path.Combine(owner.SessionDirectory, "stop.request"), owner.Session.LaunchId.ToString("D"));
            return ValueTask.CompletedTask;
        }

        public ValueTask ForceStopAsync(ProcessIdentity expected, CancellationToken token)
        {
            token.ThrowIfCancellationRequested();
            if (Probe(expected) == ProcessOwnership.Owned)
                process.Kill(entireProcessTree: true);
            return ValueTask.CompletedTask;
        }

        public IReadOnlyList<RuntimeReport> ReadReports()
        {
            if (ReadyPublished) return [];
            if (attached)
            {
                // RuntimeManager accepted the delayed v1 signal from this same process and
                // session before allowing its dependent simulation slot to attach.
                ReadyPublished = true;
                return [new(JsonSerializer.Serialize(new
                {
                    schema_version = 1, installation_id = owner.Session.InstallationId,
                    launch_id = owner.Session.LaunchId, generation = owner.Session.Generation,
                    sequence = 1, component = "simulation", @event = "ready"
                }))];
            }
            var path = Path.Combine(owner.SessionDirectory, "ready.json");
            if (!DesktopLaunch.MatchesReadyFile(path, owner.Session.LaunchId)) return [];
            ReadyPublished = true;
            return [new(File.ReadAllText(path), LegacyDesktopReady: true)];
        }

        public void Dispose()
        {
            if (!attached) process.Dispose();
        }
    }
}
