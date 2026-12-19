using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using OperatorComplex.Launcher.Services;
using Xunit;

namespace OperatorComplex.Launcher.Tests;

public sealed class DesktopLaunchTests : IDisposable
{
    private readonly DirectoryInfo _directory = Directory.CreateTempSubdirectory("launcher-ready-test-");
    private readonly Guid _launchId = Guid.NewGuid();
    private string ReadyFile => Path.Combine(_directory.FullName, "ready.json");

    private string ReadyJson(Guid? id = null, int version = 1, string kind = "ready") =>
        $$"""{"schema_version":{{version}},"event":"{{kind}}","launch_id":"{{id ?? _launchId}}"}""";

    private Task<DesktopStartStatus> WaitAsync(Func<bool>? hasExited = null, CancellationToken token = default,
        int milliseconds = 400) =>
        DesktopLaunch.WaitForReadyAsync(ReadyFile, _launchId, hasExited ?? (() => false),
            TimeSpan.FromMilliseconds(milliseconds), token);

    [Fact]
    public void ParsesAnExplicitExecutableAndKeepsArgumentsAsSeparateValues()
    {
        Assert.Null(DesktopLaunchOptions.Parse([]));
        var executable = Path.Combine(_directory.FullName, "desktop app.exe");
        var options = DesktopLaunchOptions.Parse(["--desktop-executable", executable,
            "--desktop-arg", "path with spaces", "--desktop-arg", "--config"]);
        Assert.NotNull(options);
        Assert.Equal(executable, options.Executable);
        Assert.Equal(["path with spaces", "--config"], options.Arguments);
        Assert.Equal(TimeSpan.FromSeconds(60), options.ReadyTimeout);
        Assert.Throws<ArgumentException>(() => DesktopLaunchOptions.Parse(["--desktop-executable", "python"]));
        Assert.Throws<ArgumentException>(() => DesktopLaunchOptions.Parse(["--desktop-executable", executable,
            "--desktop-ready-timeout-seconds", "0"]));
    }

    [Fact]
    public async Task MissingConfiguredExecutableReturnsAnExplicitFailure()
    {
        var options = new DesktopLaunchOptions(Path.Combine(_directory.FullName, "absent.exe"), [], TimeSpan.FromSeconds(1));
        Assert.Equal(DesktopStartStatus.ExecutableMissing, await new DesktopLaunch(options).StartAsync(default));
    }

    [Fact]
    public async Task AcceptsOnlyTheReadySignalFromThisAttempt()
    {
        File.WriteAllText(ReadyFile, ReadyJson(Guid.NewGuid()));
        var waiting = WaitAsync(milliseconds: 3000);
        Assert.False(waiting.IsCompletedSuccessfully);
        File.WriteAllText(ReadyFile, ReadyJson());
        Assert.Equal(DesktopStartStatus.Ready, await waiting);
    }

    [Theory]
    [InlineData("missing")]
    [InlineData("malformed")]
    [InlineData("version")]
    [InlineData("event")]
    [InlineData("old-id")]
    public async Task InvalidOrMissingSignalsExpire(string mode)
    {
        var contents = mode switch
        {
            "missing" => null,
            "malformed" => "{",
            "version" => ReadyJson(version: 2),
            "event" => ReadyJson(kind: "loading"),
            _ => ReadyJson(Guid.NewGuid()),
        };
        if (contents is not null) File.WriteAllText(ReadyFile, contents);
        Assert.Equal(DesktopStartStatus.TimedOut, await WaitAsync());
    }

    [Fact]
    public async Task ExitingBeforeAcceptanceTakesPrecedenceOverReady()
    {
        File.WriteAllText(ReadyFile, ReadyJson());
        var checks = 0;
        Assert.Equal(DesktopStartStatus.ExitedBeforeReady, await WaitAsync(() => ++checks == 2));
    }

    [Fact]
    public async Task CancellationWinsBeforeTheReadyHandoff()
    {
        using var cancel = new CancellationTokenSource();
        File.WriteAllText(ReadyFile, ReadyJson());
        var checks = 0;
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => WaitAsync(() =>
        {
            if (++checks == 2) cancel.Cancel();
            return false;
        }, cancel.Token));
    }

    [Fact]
    public async Task CancelsWhileWaitingForAFile()
    {
        using var cancel = new CancellationTokenSource();
        var waiting = WaitAsync(token: cancel.Token, milliseconds: 3000);
        cancel.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => waiting);
    }

    public void Dispose() => _directory.Delete(recursive: true);
}
