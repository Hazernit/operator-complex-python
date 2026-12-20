// Compiled only in a temporary copy of the existing .NET test project.
// The release inventories are synthetic. No application binary is executed.
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using OperatorComplex.Launcher.Services;
using OperatorComplex.Runtime;
using Xunit;

namespace Research;

public sealed class ModuleBundleTests : IDisposable
{
    private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("oc-bundle-audit-");
    private const string WebotsWorld = "_internal/simulation/webots/lesson.wbt";
    private string Launcher => Path.Combine(root.FullName, "launcher");
    private string Desktop => Path.Combine(root.FullName, RuntimeBundle.Desktop);
    private string Executable => Path.Combine(Desktop, RuntimeBundle.Desktop);
    private string Metadata => Path.Combine(Desktop, "RELEASE_INFO.json");

    public ModuleBundleTests()
    {
        Directory.CreateDirectory(Launcher);
        File.WriteAllText(Path.Combine(Launcher, "RELEASE_INFO.json"), JsonSerializer.Serialize(new
        {
            component = "launcher", tag = "test-a", target = "Linux-x64"
        }));
        var files = new Dictionary<string, string>();
        foreach (var item in new[] { RuntimeBundle.Desktop, "_internal/config/demo_platforms.json",
                                     RuntimeBundle.Lesson, RuntimeBundle.Models, WebotsWorld })
        {
            var path = Path.Combine(Desktop, item);
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            File.WriteAllText(path, "plain test data");
            files[item] = Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(path)));
        }
        File.WriteAllText(Metadata, JsonSerializer.Serialize(new
        {
            edition = "new-interface", version = "0.4.0", release_tag = "test-a",
            built_on = "Linux", runtime_assets = files
        }));
    }

    private RuntimeRequest Request() => RuntimeBundle.ReadRequest(Launcher, Executable, false, 60)!;

    [Fact]
    public void MetadataForGazeboIsEnoughForInstalledProfileButNotHostReadiness()
    {
        var request = Request();
        Assert.Equal("simulation", JsonNode.Parse(request.Installation)!["profile"]!.GetValue<string>());
        Assert.Equal("desktop", JsonNode.Parse(request.Configuration)!["profile"]!.GetValue<string>());
        Assert.NotNull(RuntimeBundle.MissingRequirement(Executable, _ => false));
    }

    [Fact]
    public void NewPathInLegacyInventoryBecomesDesktopResource()
    {
        var request = Request();
        var components = JsonNode.Parse(request.Distribution)!["components"]!.AsObject();
        Assert.False(components.ContainsKey("webots"));
        Assert.Contains(components["desktop"]!["resources"]!.AsArray(), asset =>
            asset!["path"]!.GetValue<string>() == RuntimeBundle.Desktop + "/" + WebotsWorld);
        Assert.Empty(JsonNode.Parse(request.Configuration)!["enabled_optional_components"]!.AsArray());
    }

    [Fact]
    public void IncompleteGazeboMetadataRejectedBeforeDesktopPlan()
    {
        var metadata = JsonNode.Parse(File.ReadAllText(Metadata))!;
        metadata["runtime_assets"]!.AsObject().Remove(RuntimeBundle.Models);
        File.WriteAllText(Metadata, metadata.ToJsonString());
        Assert.Throws<InvalidDataException>(() => Request());
    }

    [Fact]
    public void ANewRootChangesTheInstallationId()
    {
        Assert.NotEqual(RuntimeBundle.InstallationId(root.FullName),
                        RuntimeBundle.InstallationId(Path.Combine(root.FullName, "new-location")));
    }

    [Theory]
    [InlineData(WebotsWorld, false, "asset_unavailable")]
    [InlineData(RuntimeBundle.Lesson, true, "provider_failure")]
    public async Task MissingResourceWhenOnlyDesktopRequested(string missing, bool attempted, string code)
    {
        var request = Request();
        File.Delete(Path.Combine(Desktop, missing));
        var probe = new StopBeforeProcessCreation();
        var manager = new RuntimeManager(Path.Combine(root.FullName, "state"),
            new Dictionary<string, IRuntimeProvider> { ["desktop"] = probe });
        var result = await manager.RunAsync(request);
        Assert.Equal(attempted, probe.Reached);
        Assert.Equal(RuntimeOutcome.Failed, result.Outcome);
        Assert.Equal(code, result.Error!.Code);
    }

    // A deliberate exception marks a successful hand-off to the provider.
    private sealed class StopBeforeProcessCreation : IRuntimeProvider
    {
        public bool Reached { get; private set; }
        public ValueTask CheckAsync(ComponentLaunch launch, string target, CancellationToken token) =>
            ValueTask.CompletedTask;
        public ValueTask<IRuntimeProcess> StartAsync(ComponentLaunch launch, CancellationToken token)
        {
            Reached = true;
            throw new NotSupportedException("The audit does not start a child process.");
        }
    }

    public void Dispose() => root.Delete(true);
}
