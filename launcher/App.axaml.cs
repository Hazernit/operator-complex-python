using System;
using System.Threading;
using System.Threading.Tasks;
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
            var options = DesktopLaunchOptions.Parse(desktop.Args ?? []);
            var launch = options is null ? null : new DesktopLaunch(options);
            desktop.MainWindow = CreateMainWindow(new ManifestService(),
                launchDesktop: launch is null ? null : launch.StartAsync);
        }

        base.OnFrameworkInitializationCompleted();
    }

    internal static MainWindow CreateMainWindow(ManifestService manifestService, StartupLog? log = null,
        Func<CancellationToken, Task<DesktopStartStatus>>? launchDesktop = null)
    {
        var viewModel = new MainWindowViewModel(manifestService, log, launchDesktop);
        var window = new MainWindow { DataContext = viewModel };
        viewModel.Startup.DesktopReady += window.Close;
        return window;
    }
}
