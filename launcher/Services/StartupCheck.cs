using System;
using System.Threading;
using System.Threading.Tasks;

namespace OperatorComplex.Launcher.Services;

public sealed record StartupCheck(string Title, Func<CancellationToken, Task<CheckResult>> RunAsync);

public enum CheckOutcome { Passed, Warning, Failed }

public sealed record CheckResult(CheckOutcome Outcome, string? Message = null)
{
    public static CheckResult Passed { get; } = new(CheckOutcome.Passed);
    public static CheckResult Failure(string message) => new(CheckOutcome.Failed, message);
}
