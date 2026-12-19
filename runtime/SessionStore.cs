using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace OperatorComplex.Runtime;

// The caller supplies a trusted, local, user-private root (on Windows, inherited user ACLs).
internal sealed class SessionStore(string userRoot)
{
    internal const long MaxGeneration = 9_007_199_254_740_991;

    internal string InstallationDirectory(Guid installationId) => Path.Combine(userRoot, installationId.ToString("D"));

    internal FileStream? TryAcquire(string directory)
    {
        PrivateDirectory(userRoot);
        PrivateDirectory(directory);
        try
        {
            // Keep the lock file: removing it after closing permits competing opens of different inodes.
            return new FileStream(Path.Combine(directory, "session.lock"), FileMode.OpenOrCreate,
                FileAccess.ReadWrite, FileShare.None);
        }
        catch (IOException error) when (IsContended(error))
        {
            return null;
        }
    }

    private static bool IsContended(IOException error)
    {
        var code = error.HResult & 0xFFFF;
        return OperatingSystem.IsWindows() ? code is 32 or 33 : code is 11 or 35;
    }

    internal SessionFiles Begin(string directory, Guid installation, out SessionIdentity identity)
    {
        var generationPath = Path.Combine(directory, "generation");
        long generation = 0;
        if (File.Exists(generationPath)
            && (!long.TryParse(File.ReadAllText(generationPath), NumberStyles.None, CultureInfo.InvariantCulture, out generation)
                || generation < 1 || generation >= MaxGeneration))
            throw new IOException("Invalid persisted generation");

        identity = new(installation, Guid.NewGuid(), generation + 1);
        AtomicWrite(generationPath, identity.Generation.ToString(CultureInfo.InvariantCulture));
        var files = new SessionFiles(directory, identity);
        PrivateDirectory(files.DirectoryPath);
        AtomicWrite(files.ActivePath, JsonSerializer.Serialize(identity));
        return files;
    }

    internal static void PrivateDirectory(string path)
    {
        var directory = OperatingSystem.IsWindows()
            ? Directory.CreateDirectory(path)
            : Directory.CreateDirectory(path, UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute);
        if (directory.Attributes.HasFlag(FileAttributes.ReparsePoint))
            throw new IOException("Session path may not be a symbolic link");
        const UnixFileMode sharedAccess = UnixFileMode.GroupRead | UnixFileMode.GroupWrite | UnixFileMode.GroupExecute
            | UnixFileMode.OtherRead | UnixFileMode.OtherWrite | UnixFileMode.OtherExecute;
        if (!OperatingSystem.IsWindows() && (File.GetUnixFileMode(path) & sharedAccess) != 0)
            throw new IOException("Session directory must be private");
    }

    internal static void AtomicWrite(string path, string content, bool overwrite = true)
    {
        var temporary = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            using (var stream = new FileStream(temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                stream.Write(System.Text.Encoding.UTF8.GetBytes(content));
                stream.Flush(flushToDisk: true);
            }
            File.Move(temporary, path, overwrite);
        }
        finally
        {
            File.Delete(temporary);
        }
    }
}

internal sealed class SessionFiles(string installationDirectory, SessionIdentity identity)
{
    internal string ActivePath { get; } = Path.Combine(installationDirectory, "active.json");
    internal string DirectoryPath { get; } = Path.Combine(installationDirectory, identity.LaunchId.ToString("D"));

    internal void WriteSnapshot(JsonObject snapshot) =>
        SessionStore.AtomicWrite(Path.Combine(DirectoryPath, "session.json"), snapshot.ToJsonString());

    internal void Log(DateTimeOffset utc, string action, string? component = null, string? detail = null,
        ProcessIdentity? process = null)
    {
        var record = new
        {
            utc, action, component, detail,
            pid = process?.Pid, process_created_at = process?.CreatedAt,
            launch_id = identity.LaunchId, generation = identity.Generation
        };
        File.AppendAllText(Path.Combine(DirectoryPath, "journal.jsonl"), JsonSerializer.Serialize(record) + "\n");
    }

    internal void WriteStop(string component, string reason)
    {
        var channel = Path.Combine(DirectoryPath, "commands", component);
        SessionStore.PrivateDirectory(Path.GetDirectoryName(channel)!);
        SessionStore.PrivateDirectory(channel);
        var command = new
        {
            schema_version = 1, installation_id = identity.InstallationId, launch_id = identity.LaunchId,
            generation = identity.Generation, sequence = 1, component, @event = "stop_requested", reason
        };
        SessionStore.AtomicWrite(Path.Combine(channel, "1.json"), JsonSerializer.Serialize(command), overwrite: false);
    }
}
