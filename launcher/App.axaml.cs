using Avalonia;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Markup.Xaml;
using OperatorComplex.Launcher.Services;
using OperatorComplex.Launcher.ViewModels;
using OperatorComplex.Launcher.Views;

namespace OperatorComplex.Launcher;

public partial class App : Application
{
    public override void Initialize()
    {
        AvaloniaXamlLoader.Load(this);
    }

    public override void OnFrameworkInitializationCompleted()
    {
        if (ApplicationLifetime is IClassicDesktopStyleApplicationLifetime desktop)
        {
            desktop.MainWindow = CreateMainWindow(new ManifestService());
        }

        base.OnFrameworkInitializationCompleted();
    }

    internal static MainWindow CreateMainWindow(ManifestService manifestService) => new()
    {
        DataContext = new MainWindowViewModel(manifestService),
    };
}
