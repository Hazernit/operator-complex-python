using System;
using System.Collections.Generic;
using CommunityToolkit.Mvvm.Input;
using OperatorComplex.Launcher.Models;
using OperatorComplex.Launcher.Services;

namespace OperatorComplex.Launcher.ViewModels;

public sealed class MainWindowViewModel : ViewModelBase
{
    private readonly LauncherManifest? _manifest;
    private string? _launchStatus;

    public MainWindowViewModel(ManifestService manifestService)
    {
        (_manifest, ErrorMessage) = manifestService.LoadManifest();
        StartCommand = new RelayCommand(ShowLaunchStatus, () => HasManifest);
    }

    public string AppName => _manifest?.AppName ?? "Приветственное окно";
    public string? Subtitle => _manifest?.Subtitle;
    public string? Organization => _manifest?.Organization;
    public string? VersionLabel => _manifest is null ? null : $"Версия приложения {_manifest.Version}";
    public bool HasManifest => _manifest is not null;
    public bool IsDemoTeam => _manifest?.IsDemoTeam == true;
    public IReadOnlyList<TeamMember> Team => _manifest is null ? Array.Empty<TeamMember>() : _manifest.Team;
    public string? ErrorMessage { get; }
    public bool HasError => ErrorMessage is not null;
    public IRelayCommand StartCommand { get; }

    public string? LaunchStatus
    {
        get => _launchStatus;
        private set
        {
            if (SetProperty(ref _launchStatus, value))
            {
                OnPropertyChanged(nameof(HasLaunchStatus));
            }
        }
    }

    public bool HasLaunchStatus => LaunchStatus is not null;

    private void ShowLaunchStatus()
    {
        LaunchStatus = "Запуск основного приложения появится с экраном инициализации.";
    }
}
