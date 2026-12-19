using System.Text.Json.Serialization;

namespace OperatorComplex.Runtime;

public sealed record RuntimeRequest(string Distribution, string Installation, string Configuration, string InstallationRoot);

public sealed record SessionIdentity(
    [property: JsonPropertyName("installation_id")] Guid InstallationId,
    [property: JsonPropertyName("launch_id")] Guid LaunchId,
    [property: JsonPropertyName("generation")] long Generation);

public sealed record RuntimeError(
    [property: JsonPropertyName("code")] string Code,
    [property: JsonPropertyName("retryable")] bool Retryable,
    [property: JsonPropertyName("user_action")] string UserAction);

public enum RuntimeOutcome { Existing, Stopped, Cancelled, Failed, RecoveryRequired }

public sealed record RuntimeResult(RuntimeOutcome Outcome, SessionIdentity? Session = null, RuntimeError? Error = null);

public sealed record ProcessIdentity(int Pid, DateTimeOffset CreatedAt);
public enum ProcessOwnership { Owned, Exited, Unverified }

public sealed record ComponentLaunch(
    SessionIdentity Session, string Component, string Entrypoint, string SessionDirectory);

public sealed record RuntimeReport(string Json, bool LegacyDesktopReady = false);

public interface IRuntimeProvider
{
    ValueTask CheckAsync(ComponentLaunch launch, string target, CancellationToken cancellationToken);

    // Hand off a newly owned resource even if cancellation arrives after creation. If no handle
    // can be returned, the provider is responsible for rolling back its own partial allocation.
    ValueTask<IRuntimeProcess> StartAsync(ComponentLaunch launch, CancellationToken cancellationToken);
}

public interface IRuntimeProcess : IDisposable
{
    ComponentLaunch Owner { get; }
    ProcessIdentity Identity { get; }

    // Probe and both stop operations must bind to the original OS resource, including creation
    // identity. Never reopen or signal a resource using only its name or PID.
    ProcessOwnership Probe(ProcessIdentity expected);
    ValueTask RequestStopAsync(ProcessIdentity expected, CancellationToken cancellationToken);
    ValueTask ForceStopAsync(ProcessIdentity expected, CancellationToken cancellationToken);

    // Drain published observations in sequence order from this resource's authenticated channel.
    // Return promptly. Dispose releases provider handles, without signalling any process.
    IReadOnlyList<RuntimeReport> ReadReports();
}
