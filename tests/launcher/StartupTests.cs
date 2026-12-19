using System;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using System.Threading.Tasks;
using OperatorComplex.Launcher.Services;
using OperatorComplex.Launcher.ViewModels;
using Xunit;

namespace OperatorComplex.Launcher.Tests;

public sealed class StartupTests : IDisposable
{
    private readonly DirectoryInfo _directory = Directory.CreateTempSubdirectory("launcher-startup-");
    private string ManifestPath => Path.Combine(_directory.FullName, "launcher.manifest.json");
    private string LogPath => Path.Combine(_directory.FullName, "logs", "launcher.log");
    private static string Fixture => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "fixtures", "team-groups.json"));
    private MainWindowViewModel CreateWindow() => new(new ManifestService(ManifestPath), new StartupLog(LogPath));

    [Theory]
    [InlineData("missing", 0, "не найден")]
    [InlineData("invalid", 0, "некорректный JSON")]
    [InlineData("version", 1, "версия")]
    [InlineData("groups", 2, "состав команды")]
    public async Task ChangedManifestStopsAtFirstFailureAndRetryReopensIt(string problem, int passed, string message)
    {
        File.WriteAllText(ManifestPath, Fixture);
        var window = CreateWindow();
        var startup = window.Startup;
        var document = JsonNode.Parse(Fixture)!.AsObject();
        switch (problem)
        {
            case "missing":
                File.Delete(ManifestPath);
                break;
            case "invalid":
                File.WriteAllText(ManifestPath, "{");
                break;
            default:
                document.Remove(problem);
                File.WriteAllText(ManifestPath, document.ToJsonString());
                break;
        }

        await window.StartCommand.ExecuteAsync(null);

        Assert.True(startup.HasError);
        Assert.Contains(message, startup.Message);
        Assert.Equal(passed, startup.Completed);
        Assert.True(startup.Steps[passed].IsFailed);
        Assert.Equal(startup.Steps[passed].Title, startup.Heading);
        Assert.All(startup.Steps.Take(passed), step => Assert.True(step.IsPassed));
        Assert.All(startup.Steps.Skip(passed + 1), step => Assert.Equal(StepState.Skipped, step.State));
        Assert.Contains($"checks={passed}/3 outcome=failed", File.ReadAllText(LogPath));
        Assert.Contains(LogPath, startup.LogNotice);

        var fixedManifest = JsonNode.Parse(Fixture)!;
        fixedManifest["version"] = "0.4.1";
        File.WriteAllText(ManifestPath, fixedManifest.ToJsonString());
        await startup.RetryCommand.ExecuteAsync(null);

        Assert.False(startup.HasError);
        Assert.Null(startup.LogNotice);
        Assert.Equal("Khokhloma Edition · v0.4.1", window.VersionLabel);
        Assert.Equal(3, startup.Completed);
        Assert.All(startup.Steps, step => Assert.True(step.IsPassed));
        Assert.Equal(2, File.ReadAllLines(LogPath).Length);
    }

    [Fact]
    public async Task WelcomeCanRecoverFromMissingManifestWithoutRestarting()
    {
        var window = CreateWindow();
        Assert.False(window.StartCommand.CanExecute(null));
        File.WriteAllText(ManifestPath, Fixture);

        await window.Startup.RetryCommand.ExecuteAsync(null);
        window.Startup.BackCommand.Execute(null);

        Assert.False(window.HasError);
        Assert.True(window.StartCommand.CanExecute(null));
        Assert.NotEmpty(window.Groups);
    }

    [Fact]
    public async Task OneAttemptAtATimeAndCancellationDiscardsLateResult()
    {
        var pending = new TaskCompletionSource<CheckResult>(TaskCreationOptions.RunContinuationsAsynchronously);
        var calls = 0;
        var cancelled = false;
        var startup = new StartupViewModel(
        [
            new("Файл", _ => Task.FromResult(CheckResult.Passed)),
            new("Ожидание", async token =>
            {
                calls++;
                using var registration = token.Register(() => cancelled = true);
                return await pending.Task;
            }),
            new("Следующий этап", _ => Task.FromResult(CheckResult.Passed)),
        ], new StartupLog(LogPath));

        var attempt = startup.RetryCommand.ExecuteAsync(null);
        Assert.True(startup.IsRunning);
        Assert.True(startup.Steps[1].IsRunning);
        Assert.Equal("Выполнено 1 из 3", startup.ProgressText);
        Assert.False(startup.RetryCommand.CanExecute(null));
        await startup.RetryCommand.ExecuteAsync(null);
        Assert.Equal(1, calls);
        startup.BackCommand.Execute(null);
        Assert.True(cancelled);
        pending.SetResult(CheckResult.Passed);
        await attempt;

        Assert.Equal(1, startup.Completed);
        Assert.True(startup.Steps[1].IsCancelled);
        Assert.Equal(StepState.Skipped, startup.Steps[2].State);
        Assert.False(startup.HasError);
        Assert.False(startup.IsRunning);
        Assert.Contains("outcome=cancelled", File.ReadAllText(LogPath));
        await startup.RetryCommand.ExecuteAsync(null);
        Assert.Equal(2, calls);
        Assert.Equal(3, startup.Completed);
    }

    [Fact]
    public async Task OptionalWarningStaysVisibleAndDoesNotBlockRemainingChecks()
    {
        var startup = new StartupViewModel(
        [
            new("Необязательный ресурс", _ => Task.FromResult(new CheckResult(CheckOutcome.Warning, "Файл отсутствует"))),
            new("Обязательный ресурс", _ => Task.FromResult(CheckResult.Passed)),
        ], new StartupLog(LogPath));
        await startup.RetryCommand.ExecuteAsync(null);

        Assert.False(startup.HasError);
        Assert.True(startup.Steps[0].IsWarning);
        Assert.Equal("Файл отсутствует", startup.Steps[0].Detail);
        Assert.True(startup.Steps[1].IsPassed);
        Assert.Equal(2, startup.Completed);
        Assert.Contains("outcome=warning", File.ReadAllText(LogPath));
    }

    [Fact]
    public async Task UnexpectedExceptionIsNotCopiedIntoMessageOrLog()
    {
        const string privateData = "private-test-value";
        var startup = new StartupViewModel(
            [new("Проверка", _ => throw new IOException(privateData))], new StartupLog(LogPath));
        await startup.RetryCommand.ExecuteAsync(null);

        Assert.True(startup.HasError);
        Assert.DoesNotContain(privateData, startup.Message);
        Assert.DoesNotContain(privateData, File.ReadAllText(LogPath));
    }

    [Fact]
    public async Task UnwritableLogDoesNotChangeCheckResultsOrPreventRetry()
    {
        var startup = new StartupViewModel(
            [new("Проверка", _ => Task.FromResult(CheckResult.Passed))], new StartupLog(_directory.FullName));
        await startup.RetryCommand.ExecuteAsync(null);

        Assert.Contains("Не удалось записать", startup.LogNotice);
        Assert.False(startup.HasError);
        Assert.True(startup.RetryCommand.CanExecute(null));
        Assert.Equal(1, startup.Completed);
    }

    [Fact]
    public async Task DesktopHandoffWaitsForReadyAndKeepsMeasuredCheckCount()
    {
        var signal = new TaskCompletionSource<DesktopStartStatus>(TaskCreationOptions.RunContinuationsAsynchronously);
        var startup = new StartupViewModel(
            [new("Манифест", _ => Task.FromResult(CheckResult.Passed))], new StartupLog(LogPath), _ => signal.Task);
        var handoffs = 0;
        startup.DesktopReady += () => handoffs++;

        var attempt = startup.RetryCommand.ExecuteAsync(null);
        Assert.True(startup.IsWaitingForDesktop);
        Assert.True(startup.IsRunning);
        Assert.Equal(1, startup.Completed);
        Assert.Equal(0, handoffs);
        signal.SetResult(DesktopStartStatus.Ready);
        await attempt;

        Assert.Equal(1, handoffs);
        Assert.False(startup.IsRunning);
        Assert.False(startup.IsWaitingForDesktop);
        Assert.Contains("outcome=ready", File.ReadAllText(LogPath));
    }

    [Fact]
    public async Task TimeoutPreservesPassedChecksAndAllowsAnotherAttempt()
    {
        var attempts = 0;
        var startup = new StartupViewModel(
            [new("Манифест", _ => Task.FromResult(CheckResult.Passed))], new StartupLog(LogPath),
            _ => Task.FromResult(++attempts == 1 ? DesktopStartStatus.TimedOut : DesktopStartStatus.Ready));
        var handoffs = 0;
        startup.DesktopReady += () => handoffs++;

        await startup.RetryCommand.ExecuteAsync(null);
        Assert.True(startup.HasError);
        Assert.Equal(1, startup.Completed);
        Assert.True(startup.Steps[0].IsPassed);
        Assert.Contains("не подтвердил готовность", startup.Message);
        Assert.Equal(0, handoffs);

        await startup.RetryCommand.ExecuteAsync(null);
        Assert.False(startup.HasError);
        Assert.Equal(1, handoffs);
        Assert.Equal(2, attempts);
        Assert.Collection(File.ReadAllLines(LogPath), first => Assert.Contains("outcome=timeout", first),
            second => Assert.Contains("outcome=ready", second));
    }

    public void Dispose() => _directory.Delete(recursive: true);
}
