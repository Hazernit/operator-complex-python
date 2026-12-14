using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using CommunityToolkit.Mvvm.Input;
using OperatorComplex.Launcher.Models;
using OperatorComplex.Launcher.Services;

namespace OperatorComplex.Launcher.ViewModels;

public sealed class MainWindowViewModel : ViewModelBase
{
    private LauncherManifest? _manifest;

    public MainWindowViewModel(ManifestService manifestService, StartupLog? log = null,
        Func<CancellationToken, Task<DesktopStartStatus>>? launchDesktop = null)
    {
        (_manifest, ErrorMessage) = manifestService.LoadManifest();
        Startup = new StartupViewModel(manifestService.CreateStartupChecks(RefreshManifest),
            log ?? new StartupLog(), launchDesktop);
        StartCommand = new AsyncRelayCommand(Startup.RunAsync, () => HasManifest && !Startup.IsVisible);
        Startup.PropertyChanged += (_, args) =>
        {
            if (args.PropertyName == nameof(Startup.IsVisible))
            {
                StartCommand.NotifyCanExecuteChanged();
            }
        };
    }

    public string AppName => _manifest?.AppName ?? "Приветственное окно";
    public string? Subtitle => _manifest?.Subtitle;
    public string? Organization => _manifest?.Organization;
    public string? VersionLabel => _manifest is null ? null : $"Khokhloma Edition · v{_manifest.Version}";
    public int ParticipantCount => _manifest is null ? 0 : Groups.Prepend(_manifest.Leadership)
        .SelectMany(group => group.Members)
        .Select(member => member.Name.Trim())
        .Distinct(StringComparer.OrdinalIgnoreCase)
        .Count();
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
    public IReadOnlyList<TeamGroup> Groups => _manifest switch
    {
        { AdditionalParticipants: { } additional } => [.. _manifest.Groups, additional],
        { } manifest => manifest.Groups,
        _ => Array.Empty<TeamGroup>(),
    };
    public bool HasPendingNames => HasPendingMember(Leadership) || Groups.Any(HasPendingMember);
    public string? ErrorMessage { get; private set; }
    public bool HasError => ErrorMessage is not null;
    public IAsyncRelayCommand StartCommand { get; }
    public StartupViewModel Startup { get; }

    private void RefreshManifest(LauncherManifest manifest)
    {
        _manifest = manifest;
        ErrorMessage = null;
        OnPropertyChanged(nameof(AppName));
        OnPropertyChanged(nameof(Subtitle));
        OnPropertyChanged(nameof(Organization));
        OnPropertyChanged(nameof(VersionLabel));
        OnPropertyChanged(nameof(HasManifest));
        OnPropertyChanged(nameof(IsDemoTeam));
        OnPropertyChanged(nameof(Leadership));
        OnPropertyChanged(nameof(Groups));
        OnPropertyChanged(nameof(HasPendingNames));
        OnPropertyChanged(nameof(ParticipantCount));
        OnPropertyChanged(nameof(TeamCaption));
        StartCommand.NotifyCanExecuteChanged();
        OnPropertyChanged(nameof(ErrorMessage));
        OnPropertyChanged(nameof(HasError));
    }

    private static bool HasPendingMember(TeamGroup? group) => group?.Members.Any(member => member.NamePending) == true;
}
