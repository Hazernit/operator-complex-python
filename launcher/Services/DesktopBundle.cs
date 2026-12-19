using System;
using System.IO;

namespace OperatorComplex.Launcher.Services;

internal static class DesktopBundle
{
    private const string DesktopName = "OperatorComplexNewInterface";

    internal static bool IsLocalAbsolutePath(string path) => Path.IsPathFullyQualified(path)
        && (!OperatingSystem.IsWindows() || !path.Replace('/', '\\').StartsWith(@"\\", StringComparison.Ordinal));

    internal static string? Find(string launcherDirectory)
    {
        if (!IsLocalAbsolutePath(launcherDirectory)) return null;
        var launcher = new DirectoryInfo(launcherDirectory);
        if (launcher.Name != "launcher" || launcher.Parent is not { } bundleRoot || !launcher.Exists || IsLink(launcher)) return null;

        // The DEV component archives extract side by side under the same directory.
        string[] layout = OperatingSystem.IsMacOS()
            ? [$"{DesktopName}.app", "Contents", "MacOS", DesktopName]
            : [DesktopName, OperatingSystem.IsWindows() ? $"{DesktopName}.exe" : DesktopName];
        if (!OperatingSystem.IsMacOS() && !OperatingSystem.IsWindows() && !OperatingSystem.IsLinux()) return null;

        var directory = bundleRoot.FullName;
        foreach (var name in layout[..^1])
        {
            directory = Path.Combine(directory, name);
            var child = new DirectoryInfo(directory);
            if (!child.Exists || IsLink(child)) return null;
        }

        var executable = new FileInfo(Path.Combine(directory, layout[^1]));
        return executable.Exists && !IsLink(executable) ? executable.FullName : null;
    }

    private static bool IsLink(FileSystemInfo entry) => (entry.Attributes & FileAttributes.ReparsePoint) != 0;
}
