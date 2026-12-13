using System;
using System.IO;
using System.Threading.Tasks;

namespace OperatorComplex.Launcher.Services;

public sealed class StartupLog(string? path = null)
{
    public string FilePath { get; } = path ?? Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData, Environment.SpecialFolderOption.DoNotVerify),
        "OperatorComplex", "logs", "launcher.log");

    // Never log manifest contents, command lines or exception messages.
    internal Task<bool> WriteAsync(int completed, int total, string outcome) => Task.Run(() =>
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(FilePath))!);
            File.AppendAllText(FilePath,
                $"{DateTimeOffset.UtcNow:O} checks={completed}/{total} outcome={outcome}{Environment.NewLine}");
            return true;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        {
            return false;
        }
    });
}
