using System;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using System.Threading.Tasks;
using OperatorComplex.Launcher.Services;
using OperatorComplex.Launcher.ViewModels;
using Xunit;

namespace OperatorComplex.Launcher.Tests;

public sealed class ManifestServiceTests : IDisposable
{
    private readonly DirectoryInfo _directory = Directory.CreateTempSubdirectory("launcher-tests-");
    private string ManifestPath => Path.Combine(_directory.FullName, "launcher.manifest.json");
    private static string FixturePath => Path.Combine(AppContext.BaseDirectory, "fixtures", "team-groups.json");

    [Fact]
    public async Task ReadsRequiredValuesAndChecksTheSameManifestOnStart()
    {
        File.Copy(FixturePath, ManifestPath);
        var viewModel = new MainWindowViewModel(new ManifestService(ManifestPath),
            new StartupLog(Path.Combine(_directory.FullName, "launcher.log")));

        Assert.False(viewModel.HasError);
        Assert.Equal("Operator Complex", viewModel.AppName);
        Assert.Equal("Единый операторский комплекс", viewModel.Subtitle);
        Assert.Equal("Московский Политех", viewModel.Organization);
        Assert.Equal("Khokhloma Edition · v0.4.0", viewModel.VersionLabel);
        Assert.All(viewModel.Groups, group => Assert.Null(group.TitleEn));
        Assert.Null(viewModel.Leadership!.Members[0].Role);
        Assert.True(viewModel.IsDemoTeam);
        Assert.True(viewModel.HasPendingNames);
        var lead = Assert.Single(viewModel.Leadership!.Members);
        Assert.Equal("Александрова-Северова Александра Константиновна", lead.Name);
        Assert.Equal(6, viewModel.Groups.Count);
        var qa = Assert.Single(viewModel.Groups, group => group.Summary == "Вся команда проекта");
        Assert.Empty(qa.Members);
        Assert.Contains("Интеграционные проверки", qa.Note);
        var communications = Assert.Single(viewModel.Groups, group => group.Title == "Координация проекта и коммуникации");
        Assert.Equal("Координация · Отчётность · Презентации", communications.Note);
        Assert.Equal("Направление уточняется", viewModel.Groups[^1].Note);
        Assert.True(viewModel.StartCommand.CanExecute(null));

        await viewModel.StartCommand.ExecuteAsync(null);

        Assert.True(viewModel.Startup.IsVisible);
        Assert.False(viewModel.Startup.IsRunning);
        Assert.False(viewModel.Startup.HasError);
        Assert.Equal(3, viewModel.Startup.Completed);
        Assert.All(viewModel.Startup.Steps, step => Assert.True(step.IsPassed));
        Assert.Contains("проверить конфигурацию", viewModel.Startup.Message);
        Assert.False(viewModel.StartCommand.CanExecute(null));
        viewModel.Startup.BackCommand.Execute(null);
        Assert.False(viewModel.Startup.IsVisible);
        Assert.True(viewModel.StartCommand.CanExecute(null));
    }

    [Fact]
    public void BundledManifestShowsApprovedRolesAndCountsParticipantsOnce()
    {
        var viewModel = new MainWindowViewModel(new ManifestService());

        Assert.False(viewModel.HasError);
        Assert.False(viewModel.IsDemoTeam);
        Assert.Equal("11 участников", viewModel.TeamCaption);
        Assert.False(viewModel.HasPendingNames);
        var lead = viewModel.Leadership!;
        Assert.Equal("Project Leadership & Architecture", lead.TitleEn);
        Assert.Equal("Team Lead & Software Architect", Assert.Single(lead.Members).Role);
        Assert.Equal("DevOps Engineer · Release Engineering", lead.Members[0].AdditionalRole);
        Assert.Equal(new[] { "Frontend Engineering", "Backend Engineering", "Robotics Simulation Engineering",
            "Quality Assurance (QA)", "Project Managers" },
            viewModel.Groups.Select(group => group.TitleEn));
        Assert.Equal("Frontend Developer", Assert.Single(viewModel.Groups[0].Members).Role);
        Assert.All(viewModel.Groups[1].Members, member => Assert.Equal("Backend Developer", member.Role));
        Assert.All(viewModel.Groups[2].Members, member => Assert.Equal("Robotics Simulation Engineer", member.Role));
        Assert.Empty(viewModel.Groups[3].Members);
        Assert.Equal("Shared Quality Responsibility", viewModel.Groups[3].SummaryEn);
        Assert.All(viewModel.Groups[3].Responsibilities, item => Assert.Null(item.Icon));
        var managers = viewModel.Groups[4];
        Assert.Equal(2, managers.Members.Count);
        Assert.All(managers.Members, member => Assert.Equal("Менеджер проекта · Project Manager", member.Role));
        Assert.Equal(new[] { "users", "clipboard-list", "presentation", "mic" },
            managers.Responsibilities.Select(item => item.Icon));
        Assert.Contains(viewModel.Groups[2].Members, member => member.Name == "Теняков Егор Викторович");
        Assert.Contains(viewModel.Groups[2].Members, member => member.Name == "Викулов Иван Александрович");
    }

    [Fact]
    public void SharedMembershipAndQualitySummaryDoNotInflateCount()
    {
        var document = JsonNode.Parse(File.ReadAllText(FixturePath))!;
        document["groups"] = new JsonArray(document["groups"]![1]!.DeepClone(), document["groups"]![3]!.DeepClone());
        document["additionalParticipants"] = null;
        File.WriteAllText(ManifestPath, document.ToJsonString());

        var viewModel = new MainWindowViewModel(new ManifestService(ManifestPath));
        Assert.Equal("2 участника", viewModel.TeamCaption);
    }

    [Fact]
    public void MissingFileShowsErrorAndDisablesLaunch()
    {
        var viewModel = new MainWindowViewModel(new ManifestService(ManifestPath));

        Assert.True(viewModel.HasError);
        Assert.Contains("не найден", viewModel.ErrorMessage);
        Assert.Empty(viewModel.Groups);
        Assert.Null(viewModel.Leadership);
        Assert.False(viewModel.StartCommand.CanExecute(null));
    }

    [Fact]
    public void InvalidJsonReturnsItsOwnError()
    {
        File.WriteAllText(ManifestPath, "{");

        var (manifest, error) = new ManifestService(ManifestPath).LoadManifest();

        Assert.Null(manifest);
        Assert.Contains("некорректный JSON", error);
    }

    [Theory]
    [InlineData("version")]
    [InlineData("leadership")]
    [InlineData("groups")]
    public void MissingRequiredDataIsRejected(string field)
    {
        var document = JsonNode.Parse(File.ReadAllText(FixturePath))!.AsObject();
        Assert.True(document.Remove(field));
        File.WriteAllText(ManifestPath, document.ToJsonString());

        var (manifest, error) = new ManifestService(ManifestPath).LoadManifest();

        Assert.Null(manifest);
        Assert.Contains("должны быть заполнены", error);
    }

    [Theory]
    [InlineData("null")]
    [InlineData("[]")]
    [InlineData("[null]")]
    [InlineData("[{\"name\": \" \"}]")]
    public void MalformedMembershipIsRejected(string members)
    {
        var document = JsonNode.Parse(File.ReadAllText(FixturePath))!;
        document["groups"]![0]!["members"] = JsonNode.Parse(members);
        File.WriteAllText(ManifestPath, document.ToJsonString());

        var (manifest, error) = new ManifestService(ManifestPath).LoadManifest();

        Assert.Null(manifest);
        Assert.Contains("должны быть заполнены", error);
    }

    public void Dispose() => _directory.Delete(recursive: true);
}
