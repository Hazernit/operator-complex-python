using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using OperatorComplex.Launcher.Services;
using OperatorComplex.Launcher.ViewModels;
using Xunit;

namespace OperatorComplex.Launcher.Tests;

public class RuntimePreparationTests
{
    private const string Base = "os=ubuntu\nversion=24.04\narch=x86_64\npython=3.12.3\nguard=1\npolkit=1\ndisplay=1\ngl=4.5\n";
    private const string Complete = Base + "ros=1\nsim=8.15.0\nsdf=14.9.0\ntransport=1\nbridge=1\n";
    private const string Plan = "Inst ros-jazzy-ros-base (0.11.0 ROS)\nInst ros-jazzy-ros-gz (1.0.25 ROS)\n0 upgraded, 2 newly installed, 0 to remove and 0 not upgraded.\n";

    private sealed class Tools : ISystemTools
    {
        public string Probe = Complete;
        public int ProbeExit;
        public bool Available = true;
        public string Installed = "Ubuntu-24.04\r\n";
        public int InstalledExit;
        public string Running = "Ubuntu-24.04\r\n";
        public int RunningExit;
        public string Vm = "Running";
        public string Preview = Plan;
        public int InstallExit;
        public List<(string Program, string[] Args, bool Install, bool Handoff)> Calls { get; } = [];

        public bool Exists(string path) => Available;
        public Task<ToolResult> RunAsync(string program, string[] arguments, CancellationToken token,
            bool packageTransaction = false, bool handoff = false)
        {
            token.ThrowIfCancellationRequested();
            Calls.Add((program, arguments, packageTransaction, handoff));
            return Task.FromResult<ToolResult>(arguments[0] switch
            {
                "--simulate" => new(0, Preview),
                "--disable-internal-agent" => new(InstallExit, ""),
                "--list" when arguments.Contains("--running") => new(RunningExit, Running),
                "--list" => new(InstalledExit, Installed),
                "list" => new(0, Vm),
                _ => new(ProbeExit, Probe)
            });
        }
    }

    private static RuntimePreparation Check(Tools tools, EnvironmentKind kind = EnvironmentKind.Ubuntu, bool lesson = true) =>
        new(tools, kind, "v-test", lesson);

    [Fact]
    public async Task HealthyLinuxNeedsNoNetworkOrPackageManager()
    {
        var tools = new Tools();
        var report = await Check(tools).InspectAsync(default);
        Assert.True(report.Ready);
        Assert.False(report.ConfirmGraphics);
        Assert.Equal(PreparationAction.None, report.Action);
        Assert.Contains("8.15.0", report.Details);
        var probe = Assert.Single(tools.Calls);
        Assert.Equal("/bin/bash", probe.Program);
        Assert.DoesNotContain("apt-get", probe.Args.Last());
        Assert.DoesNotContain("--disable-internal-agent", probe.Args.Last());
        Assert.Contains("gz sim --force-version 8 --versions", probe.Args.Last());
    }

    [Theory]
    [InlineData("display=1", false, false)]
    [InlineData("gl=4.5", true, true)]
    [InlineData("bridge=1", true, false)]
    [InlineData("python=3.12.3", false, false)]
    [InlineData("arch=x86_64", false, false)]
    public async Task ChecksDoNotConfuseOptionalAndRequiredComponents(string erase, bool ready, bool warning)
    {
        var tools = new Tools { Probe = Complete.Replace(erase, "") };
        var report = await Check(tools).InspectAsync(default);
        Assert.Equal(ready, report.Ready);
        Assert.Equal(warning, report.ConfirmGraphics);
        Assert.Equal(PreparationAction.None, report.Action);
        Assert.Single(tools.Calls);
    }

    [Theory]
    [InlineData("gl=3.3.0", true)]
    [InlineData("glx=3.3.42", true)]
    [InlineData("gl=4.2.0", false)]
    [InlineData("glx=4.6", false)]
    [InlineData("gl=unknown", true)]
    public async Task GraphicsCheckUsesApiVersionOnly(string graphics, bool warning)
    {
        var tools = new Tools { Probe = Complete.Replace("gl=4.5", graphics) };
        var report = await Check(tools).InspectAsync(default);
        Assert.True(report.Ready);
        Assert.Equal(warning, report.ConfirmGraphics);
    }

    [Fact]
    public async Task APreviewNeedsExplicitConsentAndRevalidationOfExactVersions()
    {
        var tools = new Tools { Probe = Base };
        var service = Check(tools);
        var preview = await service.InspectAsync(default);
        Assert.Equal(PreparationAction.Install, preview.Action);
        Assert.Contains("ros-jazzy-ros-gz", preview.Details);
        Assert.Equal("--simulate", tools.Calls.Last().Args[0]);
        Assert.Contains("не подтверждены", await service.ApplyAsync(preview, false, default));
        Assert.Equal(2, tools.Calls.Count);
        tools.Preview = Plan.Replace("0.11.0", "0.12.3");
        Assert.Contains("изменился", await service.ApplyAsync(preview, true, default));
        Assert.DoesNotContain(tools.Calls, call => call.Install);
    }

    [Theory]
    [InlineData(0, "завершил")]
    [InlineData(126, "отменили")]
    [InlineData(127, "не подтвердила")]
    [InlineData(100, "не завершена")]
    public async Task ApprovalOnlyAuthorizesFixedPackagesUnderPolkit(int exit, string expected)
    {
        var tools = new Tools { Probe = Base, InstallExit = exit };
        var service = Check(tools);
        var report = await service.InspectAsync(default);
        Assert.Contains(expected, await service.ApplyAsync(report, true, default));
        var request = Assert.Single(tools.Calls, call => call.Install);
        Assert.Equal("/usr/bin/pkexec", request.Program);
        Assert.Equal(new[] { "--disable-internal-agent", "/usr/bin/apt-get", "--no-remove", "--no-upgrade",
            "--assume-yes", "install", "ros-jazzy-ros-base", "ros-jazzy-ros-gz" }, request.Args);
        Assert.Equal(2, tools.Calls.Count(call => call.Program == RuntimePreparation.Apt));
    }

    [Theory]
    [InlineData("1 upgraded, 2 newly installed, 0 to remove and 0 not upgraded.")]
    [InlineData("0 upgraded, 0 newly installed, 0 to remove and 0 not upgraded.")]
    [InlineData("0 upgraded, 2 newly installed, 1 to remove and 0 not upgraded.")]
    [InlineData("0 upgraded, 2 newly installed, 0 to remove and 0 not upgraded.\nRemv libc6")]
    [InlineData("E: Unable to locate package")]
    public async Task RefuseUnsafeOrMissingPlans(string summary)
    {
        var tools = new Tools { Probe = Base, Preview = "Inst ros-jazzy-ros-base (1 ROS)\n" + summary };
        var report = await Check(tools).InspectAsync(default);
        Assert.Equal(PreparationAction.None, report.Action);
        Assert.False(report.Ready);
        Assert.Contains("APT", report.Details);
    }

    [Fact]
    public async Task ARepairCannotInstallIntoUnsupportedEnvironmentOrMissingBundle()
    {
        var tools = new Tools { Probe = Base };
        var service = Check(tools, lesson: false);
        var report = await service.InspectAsync(default);
        Assert.Contains("нет занятия", report.Heading);
        Assert.Single(tools.Calls);
        tools.Probe = Base.Replace("24.04", "22.04");
        Assert.Equal(PreparationAction.None, (await Check(tools).InspectAsync(default)).Action);
        Assert.DoesNotContain(tools.Calls, call => call.Program == RuntimePreparation.Apt);
    }

    [Theory]
    [InlineData(false, -2, "Превышено время проверки WSL")]
    [InlineData(true, -2, "Превышено время проверки WSL")]
    [InlineData(false, -1, "Не удалось проверить WSL")]
    [InlineData(true, -1, "Не удалось проверить WSL")]
    [InlineData(false, 1, "Не удалось проверить WSL")]
    [InlineData(true, 1, "Не удалось проверить WSL")]
    public async Task WslListFailuresKeepDesktopAvailableWithoutGuestActions(bool running, int exit, string heading)
    {
        var tools = new Tools { InstalledExit = running ? 0 : exit, RunningExit = running ? exit : 0 };
        var service = Check(tools, EnvironmentKind.Windows);
        var report = await service.InspectAsync(default);

        Assert.Equal(heading, report.Heading);
        Assert.Contains("Desktop", report.Details);
        Assert.False(report.Ready);
        Assert.Equal(PreparationAction.None, report.Action);
        Assert.Contains("не подтверждены", await service.ApplyAsync(report, true, default));
        Assert.Equal(running ? 2 : 1, tools.Calls.Count);
        Assert.All(tools.Calls, call =>
        {
            Assert.Equal(RuntimePreparation.Wsl, call.Program);
            Assert.Equal("--list", call.Args[0]);
            Assert.False(call.Install || call.Handoff);
        });
    }

    [Theory]
    [InlineData("")]
    [InlineData("Ubuntu-24.04-backup\r\nother-guest\r\n")]
    public async Task WslReportsMissingDistroOnlyAfterASuccessfulListWithoutTheExactName(string installed)
    {
        var tools = new Tools { Installed = installed };
        var report = await Check(tools, EnvironmentKind.Windows).InspectAsync(default);

        Assert.Equal("Не найдена Ubuntu-24.04", report.Heading);
        Assert.Contains("Desktop", report.Details);
        Assert.False(report.Ready);
        Assert.Equal(PreparationAction.None, report.Action);
        var call = Assert.Single(tools.Calls);
        Assert.Equal(new[] { "--list", "--quiet" }, call.Args);
    }

    [Fact]
    public async Task WslInspectsOnlyNamedGuestAndNeverStartsWithoutConsent()
    {
        var tools = new Tools { Running = "other-guest\n" };
        var service = Check(tools, EnvironmentKind.Windows);
        var preview = await service.InspectAsync(default);
        Assert.Equal(PreparationAction.StartWsl, preview.Action);
        Assert.All(tools.Calls, call => Assert.Equal("--list", call.Args[0]));
        await service.ApplyAsync(preview, false, default);
        Assert.Equal(2, tools.Calls.Count);
        await service.ApplyAsync(preview, true, default);
        Assert.Equal(new[] { "--distribution", "Ubuntu-24.04", "--exec", "/usr/bin/true" }, tools.Calls.Last().Args);
        Assert.DoesNotContain(tools.Calls, call => call.Install);
    }

    [Theory]
    [InlineData("wsl2=1\nwslg=1\nguest_launcher=1\ntag=v-test\n", true)]
    [InlineData("wsl2=1\nwslg=1\nguest_launcher=1\ntag=stale\n", false)]
    [InlineData("wsl2=1\nguest_launcher=1\ntag=v-test\n", false)]
    [InlineData("wslg=1\nguest_launcher=1\ntag=v-test\n", false)]
    public async Task WslgRequiresMatchingGuestLauncherAndWsl2(string facts, bool mayOpen)
    {
        var tools = new Tools { Probe = Complete + facts };
        var service = Check(tools, EnvironmentKind.Windows);
        var report = await service.InspectAsync(default);
        Assert.False(report.Ready);
        Assert.Equal(mayOpen ? PreparationAction.OpenWsl : PreparationAction.None, report.Action);
        await service.ApplyAsync(report, true, default);
        Assert.Equal(mayOpen, tools.Calls.Any(call => call.Handoff));
        Assert.DoesNotContain(tools.Calls, call => call.Install);
        if (mayOpen) Assert.Equal("--choose-simulation", tools.Calls.Last().Args.Last());
    }

    [Theory]
    [InlineData("Running", 2)]
    [InlineData("Stopped", 1)]
    public async Task LimaDiagnosticsNeverInstallOrCreateMachine(string state, int expected)
    {
        var tools = new Tools { Vm = state, Probe = Complete.Replace("x86_64", "aarch64") };
        var report = await Check(tools, EnvironmentKind.Mac).InspectAsync(default);
        Assert.False(report.Ready);
        Assert.Contains("ARM64", report.Details);
        Assert.Equal(expected, tools.Calls.Count);
        Assert.All(tools.Calls, call =>
        {
            Assert.Contains("operator-complex", call.Args);
            Assert.DoesNotContain("start", call.Args);
            Assert.False(call.Install || call.Handoff);
        });
    }

    [Fact]
    public async Task CancellationAndTimeoutNeverImplyReadiness()
    {
        var tools = new Tools { ProbeExit = -2 };
        var service = Check(tools);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => service.InspectAsync(new CancellationToken(true)));
        Assert.Empty(tools.Calls);
        Assert.Contains("время", (await service.InspectAsync(default)).Heading);
    }

    [Fact]
    public async Task PreparationIsSkippedForDesktopAndAllowsReturningToWelcome()
    {
        using var root = new TemporaryFolder();
        var manifest = new ManifestService(Path.Combine(AppContext.BaseDirectory, "fixtures", "team-groups.json"));
        var launches = 0;
        var model = new MainWindowViewModel(manifest, new StartupLog(Path.Combine(root.Folder, "log")),
            _ => { launches++; return Task.FromResult(DesktopStartStatus.Ready); });
        var checks = 0;
        model.Startup.CheckSimulation = _ => { checks++; return Task.FromResult(PreparationChoice.Desktop); };
        model.Startup.UseSimulation = true;
        await model.StartCommand.ExecuteAsync(null);
        Assert.False(model.Startup.IsVisible);
        Assert.False(model.Startup.UseSimulation);
        Assert.Equal(0, launches);
        await model.StartCommand.ExecuteAsync(null);
        Assert.Equal(1, checks);
        Assert.Equal(1, launches);
    }

    private sealed class TemporaryFolder : IDisposable
    {
        public string Folder { get; } = Directory.CreateTempSubdirectory("launcher-check-").FullName;
        public void Dispose() => Directory.Delete(Folder, true);
    }
}
