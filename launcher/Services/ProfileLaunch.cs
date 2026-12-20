using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.IO;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace OperatorComplex.Launcher.Services;

internal sealed class ProfileLaunch(DesktopLaunchOptions options, string? directory = null, string? settingsPath = null)
{
    private readonly string launcher = directory ?? AppContext.BaseDirectory;
    private readonly DesktopLaunch legacy = new(options, directory);
    private readonly string preference = settingsPath ?? Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData,
            Environment.SpecialFolderOption.DoNotVerify), "OperatorComplex", "launcher-profile.txt");

    internal string? ReadPreference()
    {
        try
        {
            var file = new FileInfo(preference);
            if (!file.Exists || file.Length > 20 || file.LinkTarget != null) return null;
            var value = File.ReadAllText(preference);
            return value is "desktop" or "simulation" ? value : null;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return null; }
    }

    internal bool Remember(string? profile)
    {
        if (profile is not (null or "desktop" or "simulation")) throw new ArgumentException(nameof(profile));
        try
        {
            if (profile == null) File.Delete(preference);
            else
            {
                Directory.CreateDirectory(Path.GetDirectoryName(preference)!);
                var temporary = preference + "." + Guid.NewGuid().ToString("N");
                try
                {
                    File.WriteAllText(temporary, profile);
                    File.Move(temporary, preference, overwrite: true);
                }
                finally { File.Delete(temporary); }
            }
            return true;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return false; }
    }

    internal string? MissingSimulation { get; private set; }

    internal async Task<DesktopStartStatus> StartAsync(bool simulation, Action<string, Guid> progress,
        CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        MissingSimulation = null;
        try
        {
            if (options.Executable != null || !OperatingSystem.IsLinux())
            {
                if (!simulation) return await legacy.StartAsync(token);
                MissingSimulation = options.Executable != null
                    ? "Simulation доступен при запуске из установленного комплекта Ubuntu. Выберите Desktop."
                    : "Для Simulation нужна Ubuntu 24.04 x64 с ROS 2 Jazzy и Gazebo Harmonic. Выберите Desktop.";
                return DesktopStartStatus.SimulationUnavailable;
            }

            var executable = DesktopBundle.Find(launcher);
            if (executable == null) return DesktopStartStatus.BundleMissing;
            if (simulation && (MissingSimulation = RuntimeBundle.MissingRequirement(executable)) != null)
                return DesktopStartStatus.SimulationUnavailable;
            var timeout = simulation ? 90 : (int)Math.Min(options.ReadyTimeout.TotalSeconds, 3600);
            var request = await Task.Run(() => RuntimeBundle.ReadRequest(launcher, executable, simulation, timeout), token);
            if (request == null)
            {
                if (!simulation) return await legacy.StartAsync(token);
                MissingSimulation = "Версия Desktop не поддерживает запуск Simulation. Обновите комплект или выберите Desktop.";
                return DesktopStartStatus.SimulationUnavailable;
            }
            return await RuntimeHost.StartAsync(simulation, timeout, progress, token);
        }
        catch (Exception error) when (error is JsonException or InvalidDataException or KeyNotFoundException
            or InvalidOperationException or UnauthorizedAccessException or IOException or ArgumentException)
        {
            return DesktopStartStatus.InvalidDistribution;
        }
        catch (Win32Exception) { return DesktopStartStatus.StartFailed; }
    }
}
