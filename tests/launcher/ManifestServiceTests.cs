using System;
using System.IO;
using OperatorComplex.Launcher.Services;
using OperatorComplex.Launcher.ViewModels;
using Xunit;

namespace OperatorComplex.Launcher.Tests;

public sealed class ManifestServiceTests : IDisposable
{
    private const string ValidManifest = """
        {
          "appName": "Operator Complex",
          "subtitle": "Единый операторский комплекс",
          "organization": "Московский Политех",
          "version": "0.4.0",
          "isDemoTeam": true,
          "team": [{ "fullName": "Участник 1", "role": "Frontend" }]
        }
        """;

    private readonly DirectoryInfo _directory = Directory.CreateTempSubdirectory("launcher-tests-");
    private string ManifestPath => Path.Combine(_directory.FullName, "launcher.manifest.json");

    [Fact]
    public void ReadsRequiredValuesAndEnablesLaunchPreview()
    {
        File.WriteAllText(ManifestPath, ValidManifest);
        var viewModel = new MainWindowViewModel(new ManifestService(ManifestPath));

        Assert.False(viewModel.HasError);
        Assert.Equal("Operator Complex", viewModel.AppName);
        Assert.Equal("Единый операторский комплекс", viewModel.Subtitle);
        Assert.Equal("Московский Политех", viewModel.Organization);
        Assert.Equal("Версия приложения 0.4.0", viewModel.VersionLabel);
        Assert.True(viewModel.IsDemoTeam);
        var member = Assert.Single(viewModel.Team);
        Assert.Equal("Участник 1", member.FullName);
        Assert.Equal("Frontend", member.Role);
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
        Assert.Empty(viewModel.Team);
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
    [InlineData("\"0.4.0\"", "null")]
    [InlineData("\"Московский Политех\"", "\"\"")]
    [InlineData("[{ \"fullName\": \"Участник 1\", \"role\": \"Frontend\" }]", "[]")]
    [InlineData("[{ \"fullName\": \"Участник 1\", \"role\": \"Frontend\" }]", "[null]")]
    [InlineData("\"Frontend\"", "\" \"")]
    public void MissingRequiredDataIsRejected(string original, string replacement)
    {
        File.WriteAllText(ManifestPath, ValidManifest.Replace(original, replacement, StringComparison.Ordinal));

        var (manifest, error) = new ManifestService(ManifestPath).LoadManifest();

        Assert.Null(manifest);
        Assert.Contains("должны быть заполнены", error);
    }

    public void Dispose() => _directory.Delete(recursive: true);
}
