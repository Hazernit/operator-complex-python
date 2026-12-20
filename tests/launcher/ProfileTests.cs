using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using OperatorComplex.Launcher.Services;
using OperatorComplex.Launcher.ViewModels;
using OperatorComplex.Runtime;
using Xunit;

namespace OperatorComplex.Launcher.Tests;

public sealed class ProfileTests : IDisposable
{
    private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("launcher-profile-");
    private string Launcher => Path.Combine(root.FullName, "launcher");
    private string Desktop => Path.Combine(root.FullName, RuntimeBundle.Desktop);
    private string Executable => Path.Combine(Desktop, RuntimeBundle.Desktop);
    private string Metadata => Path.Combine(Desktop, "RELEASE_INFO.json");
    private string Preference => Path.Combine(root.FullName, "settings", "profile.txt");
    private string State => Path.Combine(root.FullName, "state");
    private ProfileLaunch Profiles => new(DesktopLaunchOptions.Parse([]), Launcher, Preference);

    public ProfileTests()
    {
        Directory.CreateDirectory(Launcher);
        File.WriteAllText(Path.Combine(Launcher, "RELEASE_INFO.json"),
            """{"component":"launcher","version":"0.1.0","tag":"dev-test","target":"Linux-x64"}""");
        var hashes = new Dictionary<string, string>();
        foreach (var name in new[] { RuntimeBundle.Desktop, "_internal/config/demo_platforms.json",
            RuntimeBundle.Lesson, RuntimeBundle.Models, RuntimeBundle.SceneFolder + "fleet_scene.py", "_internal/demo.txt" })
        {
            var path = Path.Combine(Desktop, name);
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            File.WriteAllText(path, "fixture");
            hashes[name] = Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(path)));
        }
        File.WriteAllText(Metadata, JsonSerializer.Serialize(new
        {
            edition = "new-interface", version = "0.4.0", release_tag = "dev-test", built_on = "Linux",
            runtime_assets = hashes
        }));
    }

    [Fact]
    public void SuccessfulChoicesAreAtomicAndInvalidStateFallsBackToDesktop()
    {
        Assert.Null(Profiles.ReadPreference());
        Assert.True(Profiles.Remember("simulation"));
        Assert.Equal("simulation", Profiles.ReadPreference());
        Assert.True(Profiles.Remember("desktop"));
        Assert.Equal("desktop", Profiles.ReadPreference());
        File.WriteAllText(Preference, "do-not-read-private-args");
        Assert.Null(Profiles.ReadPreference());
        Assert.Throws<ArgumentException>(() => Profiles.Remember("unknown"));
        Assert.True(Profiles.Remember(null));
        Assert.False(File.Exists(Preference));
        Assert.Empty(Directory.GetFiles(Path.GetDirectoryName(Preference)!));
    }

    [Fact]
    public async Task MissingSceneOffersDesktopWithoutOverwritingTheSavedProfile()
    {
        var path = Path.Combine(AppContext.BaseDirectory, "fixtures", "team-groups.json");
        var view = new MainWindowViewModel(new ManifestService(path), new StartupLog(Path.Combine(root.FullName, "log")));
        Assert.True(Profiles.Remember("simulation"));
        view.Startup.ConfigureProfiles(Profiles);
        Assert.True(view.Startup.UseSimulation && view.Startup.RememberProfile);
        File.Delete(Path.Combine(Desktop, RuntimeBundle.Models));
        await view.StartCommand.ExecuteAsync(null);
        Assert.True(view.Startup.HasError);
        Assert.Contains("Desktop", view.Startup.Message);
        Assert.Contains("profile-unavailable", view.Startup.Diagnostics);
        Assert.DoesNotContain(root.FullName, view.Startup.Diagnostics);
        view.Startup.DesktopCommand.Execute(null);
        Assert.False(view.Startup.IsVisible);
        Assert.True(view.Startup.UseDesktop);
        Assert.Equal("simulation", Profiles.ReadPreference());
    }

    [Fact]
    public void DiagnosticProbeAcceptsTheRosVendorBinaryAndIdentifiesEachMissingDependency()
    {
        if (!OperatingSystem.IsLinux()) return;
        var available = new HashSet<string>
        {
            Path.Combine(Desktop, RuntimeBundle.Lesson), Path.Combine(Desktop, RuntimeBundle.Models),
            "/opt/ros/jazzy/setup.bash", "/usr/bin/python3", "/opt/ros/jazzy/opt/gz_tools_vendor/bin/gz"
        };
        Assert.Null(RuntimeBundle.MissingRequirement(Executable, available.Contains));
        foreach (var path in available)
            Assert.NotNull(RuntimeBundle.MissingRequirement(Executable, name => path != name && available.Contains(name)));
    }

    [Fact]
    public void LegacyDesktopMayStartWithoutRuntimeMetadata()
    {
        File.Delete(Metadata);
        Assert.Null(RuntimeBundle.ReadRequest(Launcher, Executable, false, 60));
        File.WriteAllText(Metadata, """{"version":"0.4.0"}""");
        Assert.Null(RuntimeBundle.ReadRequest(Launcher, Executable, false, 60));
    }

    [Theory]
    [InlineData("../outside")]
    [InlineData("/usr/bin/tool")]
    [InlineData("_internal/../tool")]
    [InlineData("_internal\\tool")]
    [InlineData("D:/tool")]
    [InlineData("a//b")]
    public void InvalidAssetPathsNeverBecomeCommands(string extra)
    {
        var info = JsonNode.Parse(File.ReadAllText(Metadata))!;
        info["runtime_assets"]![extra] = new string('a', 64);
        File.WriteAllText(Metadata, info.ToJsonString());
        Assert.Throws<InvalidDataException>(() => RuntimeBundle.ReadRequest(Launcher, Executable, false, 60));
    }

    [Fact]
    public void ReleasesMustMatch()
    {
        File.WriteAllText(Metadata, File.ReadAllText(Metadata).Replace("dev-test", "dev-other"));
        Assert.Throws<InvalidDataException>(() => RuntimeBundle.ReadRequest(Launcher, Executable, false, 60));
    }

    [Theory]
    [InlineData(false, "_internal/demo.txt")]
    [InlineData(true, RuntimeBundle.SceneFolder + "fleet_scene.py")]
    public async Task EverySelectedResourceIsCheckedBeforeProcessCreation(bool simulation, string modified)
    {
        var request = RuntimeBundle.ReadRequest(Launcher, Executable, simulation, 60)!;
        var provider = new ValidationProbe();
        var manager = new RuntimeManager(State, new Dictionary<string, IRuntimeProvider>
        {
            ["desktop"] = provider, ["simulation"] = provider
        });
        File.AppendAllText(Path.Combine(Desktop, modified), "changed");
        var result = await manager.RunAsync(request);
        Assert.Equal(RuntimeOutcome.Failed, result.Outcome);
        Assert.Equal("integrity_mismatch", result.Error!.Code);
        Assert.False(provider.Started);
    }

    [Fact]
    public async Task MissingSimulationResourcesDoNotBlockTheDesktopProfile()
    {
        var request = RuntimeBundle.ReadRequest(Launcher, Executable, false, 60)!;
        File.Delete(Path.Combine(Desktop, RuntimeBundle.Lesson));
        var provider = new ValidationProbe();
        var manager = new RuntimeManager(State, new Dictionary<string, IRuntimeProvider> { ["desktop"] = provider });
        var result = await manager.RunAsync(request);
        Assert.True(provider.Started);
        Assert.Equal("provider_failure", result.Error!.Code);
    }

    [Fact]
    public void RecycledPidIsNeverTreatedAsOwned()
    {
        using var current = Process.GetCurrentProcess();
        var now = new ProcessIdentity(current.Id, current.StartTime.ToUniversalTime());
        Assert.Equal(ProcessOwnership.Owned, PackagedProvider.InspectInterrupted(now));
        Assert.Equal(ProcessOwnership.Unverified,
            PackagedProvider.InspectInterrupted(now with { CreatedAt = now.CreatedAt.AddDays(-1) }));
        Assert.False(current.HasExited);
    }

    private sealed class ValidationProbe : IRuntimeProvider
    {
        internal bool Started { get; private set; }
        public ValueTask CheckAsync(ComponentLaunch launch, string target, CancellationToken token) => ValueTask.CompletedTask;
        public ValueTask<IRuntimeProcess> StartAsync(ComponentLaunch launch, CancellationToken token)
        {
            Started = true;
            throw new InvalidOperationException("No execution in metadata tests");
        }
    }

    public void Dispose() => root.Delete(true);
}
