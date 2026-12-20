using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using OperatorComplex.Runtime;

namespace OperatorComplex.Launcher.Services;

// Adapt the metadata in the two published archives to Runtime v1. Neither manifest supplies
// a command to execute. The only process entry point is resolved by DesktopBundle.
internal static class RuntimeBundle
{
    internal const string Desktop = "OperatorComplexNewInterface";
    internal const string SceneFolder = "_internal/simulation/gazebo/";
    internal const string Lesson = SceneFolder + "fleet_lesson.py";
    internal const string Models = SceneFolder + "fleet_models.json";
    private const string Demo = "_internal/config/demo_platforms.json";

    internal static string UserRoot => Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData,
            Environment.SpecialFolderOption.DoNotVerify), "OperatorComplex", "runtime");

    internal static Guid InstallationId(string root) =>
        new(SHA256.HashData(Encoding.UTF8.GetBytes(Path.GetFullPath(root))).AsSpan(0, 16));

    internal static string? MissingRequirement(string executable, Func<string, bool>? exists = null)
    {
        if (!OperatingSystem.IsLinux() || RuntimeInformation.ProcessArchitecture != Architecture.X64)
            return "Для Simulation нужна Ubuntu 24.04 x64 с ROS 2 Jazzy и Gazebo Harmonic. На этой системе доступен Desktop.";
        exists ??= File.Exists;
        if (!exists(Path.Combine(Path.GetDirectoryName(executable)!, Lesson)) ||
            !exists(Path.Combine(Path.GetDirectoryName(executable)!, Models)))
            return "В комплекте нет учебной сцены. Установите выпуск для Simulation или выберите Desktop.";
        if (!exists("/usr/bin/python3"))
            return "Не найден системный Python 3. Установите пакет python3 в Ubuntu или выберите Desktop.";
        if (!exists("/opt/ros/jazzy/setup.bash"))
            return "Не найден ROS 2 Jazzy. Установите учебную среду на Ubuntu или выберите Desktop.";
        if (!exists("/usr/bin/gz") && !exists("/opt/ros/jazzy/opt/gz_tools_vendor/bin/gz") &&
            !exists("/opt/ros/jazzy/bin/gz"))
            return "Не найден Gazebo Harmonic. Проверьте ROS 2 Jazzy и пакет ros-jazzy-ros-gz или выберите Desktop.";
        return null;
    }

    private static JsonElement Read(string path)
    {
        var file = new FileInfo(path);
        if (!file.Exists || file.Length is 0 or > 524288 || file.LinkTarget is not null)
            throw new InvalidDataException("Invalid package metadata");
        using var stream = file.OpenRead();
        using var document = JsonDocument.Parse(stream, new JsonDocumentOptions { AllowDuplicateProperties = false });
        return document.RootElement.Clone();
    }

    internal static RuntimeRequest? ReadRequest(string launcher, string executable, bool simulation, int timeout)
    {
        var folder = Path.GetDirectoryName(executable)!;
        var info = Path.Combine(folder, "RELEASE_INFO.json");
        if (!File.Exists(info)) return null;  // Legacy portable Desktop or development run.
        var metadata = Read(info);
        if (!metadata.TryGetProperty("runtime_assets", out var assets)) return null;
        var release = metadata.GetProperty("release_tag").GetString();
        var version = metadata.GetProperty("version").GetString();
        var paired = Read(Path.Combine(launcher, "RELEASE_INFO.json"));
        if (metadata.GetProperty("edition").GetString() != "new-interface" ||
            metadata.GetProperty("built_on").GetString() != "Linux" ||
            (metadata.TryGetProperty("architecture", out var arch) && arch.GetString() is not ("x86_64" or "amd64")) ||
            paired.GetProperty("component").GetString() != "launcher" ||
            paired.GetProperty("tag").GetString() != release ||
            paired.GetProperty("target").GetString() != "Linux-x64" ||
            assets.ValueKind != JsonValueKind.Object)
            throw new InvalidDataException("Installation and release disagree");

        var hashes = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var property in assets.EnumerateObject())
        {
            var name = property.Name;
            if (name.Contains('\\') || name.Contains(':') || name.Split('/').Any(part => part is "" or "." or "..") ||
                property.Value.GetString() is not { Length: 64 } digest || !hashes.TryAdd(name, digest))
                throw new InvalidDataException("Invalid asset entry");
        }
        if (!hashes.ContainsKey(Desktop) || !hashes.ContainsKey(Demo))
            throw new InvalidDataException("Missing Desktop resources");
        bool hasScene = hashes.ContainsKey(Lesson) && hashes.ContainsKey(Models);
        if (simulation && !hasScene)
            throw new InvalidDataException("Missing Simulation resources");

        var root = Directory.GetParent(folder)!.FullName;
        var installationId = InstallationId(root);
        var profile = simulation ? "simulation" : "desktop";
        object Asset(string name) => new { path = Desktop + "/" + name, sha256 = hashes[name] };
        object Component(string entry, string[] dependencies, bool scene) => new
        {
            version, depends_on = dependencies, entrypoint = Asset(entry),
            resources = hashes.Keys.Where(name => name != entry &&
                name.StartsWith(SceneFolder, StringComparison.Ordinal) == scene).Select(Asset).ToArray()
        };
        object Profile(params string[] required) =>
            new { required_components = required, optional_components = Array.Empty<string>() };
        var profiles = new Dictionary<string, object> { ["desktop"] = Profile("desktop") };
        var components = new Dictionary<string, object> { ["desktop"] = Component(Desktop, [], false) };
        if (hasScene)
        {
            profiles["simulation"] = Profile("desktop", "simulation");
            components["simulation"] = Component(Lesson, ["desktop"], true);
        }
        else if (hashes.Keys.Any(name => name.StartsWith(SceneFolder, StringComparison.Ordinal)))
            throw new InvalidDataException("Incomplete Simulation resources");

        return new RuntimeRequest(
            JsonSerializer.Serialize(new
            {
                schema_version = 1, kind = "distribution", release_id = release,
                target = "Linux-x64", profiles, components
            }),
            JsonSerializer.Serialize(new
            {
                schema_version = 1, kind = "installation", installation_id = installationId,
                release_id = release, target = "Linux-x64", profile = hasScene ? "simulation" : "desktop",
                components = components.Keys.ToDictionary(name => name, _ => version)
            }),
            JsonSerializer.Serialize(new
            {
                schema_version = 1, kind = "configuration", installation_id = installationId, profile,
                enabled_optional_components = Array.Empty<string>(),
                ready_timeout_seconds = timeout, stop_timeout_seconds = 8
            }), root);
    }
}
