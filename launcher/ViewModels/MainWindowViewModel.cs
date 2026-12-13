using System;
using System.Collections.Generic;
using System.Linq;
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
        Groups = _manifest switch
        {
            { AdditionalParticipants: { } additional } => [.. _manifest.Groups, additional],
            { } manifest => manifest.Groups,
            _ => Array.Empty<TeamGroup>(),
        };
        if (_manifest is not null)
        {
            ParticipantCount = Groups.Prepend(_manifest.Leadership)
                .SelectMany(group => group.Members)
                .Select(member => member.Name.Trim())
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .Count();
        }
        StartCommand = new RelayCommand(ShowLaunchStatus, () => HasManifest);
    }

    public string AppName => _manifest?.AppName ?? "Приветственное окно";
    public string? Subtitle => _manifest?.Subtitle;
    public string? Organization => _manifest?.Organization;
    public string? VersionLabel => _manifest is null ? null : $"Khokhloma Edition · v{_manifest.Version}";
    public int ParticipantCount { get; }
    public string TeamCaption
    {
        get
        {
            var noun = (ParticipantCount % 100, ParticipantCount % 10) switch
            {
                (>= 11 and <= 14, _) => "участников",
                (_, 1) => "участник",
                (_, 2 or 3 or 4) => "участника",
                _ => "участников"
            };
            var notice = HasPendingNames ? " · ФИО части участников уточняются" : "";
            return $"{ParticipantCount} {noun}{notice}";
        }
    }
    public bool HasManifest => _manifest is not null;
    public bool IsDemoTeam => _manifest?.IsDemoTeam == true;
    public TeamGroup? Leadership => _manifest?.Leadership;
    public IReadOnlyList<TeamGroup> Groups { get; }
    public bool HasPendingNames => HasPendingMember(Leadership) || Groups.Any(HasPendingMember);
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

    private static bool HasPendingMember(TeamGroup? group) => group?.Members.Any(member => member.NamePending) == true;
}
