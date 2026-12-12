using System;
using System.IO;
using System.Text.Json.Nodes;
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
    public void ReadsRequiredValuesAndEnablesLaunchPreview()
    {
        File.Copy(FixturePath, ManifestPath);
        var viewModel = new MainWindowViewModel(new ManifestService(ManifestPath));

        Assert.False(viewModel.HasError);
        Assert.Equal("Operator Complex", viewModel.AppName);
        Assert.Equal("Единый операторский комплекс", viewModel.Subtitle);
        Assert.Equal("Московский Политех", viewModel.Organization);
        Assert.Equal("Версия приложения 0.4.0", viewModel.VersionLabel);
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

        viewModel.StartCommand.Execute(null);

        Assert.True(viewModel.HasLaunchStatus);
        Assert.NotEmpty(viewModel.LaunchStatus!);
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
