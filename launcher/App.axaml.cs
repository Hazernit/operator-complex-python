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
            var chooseSimulation = desktop.Args is ["--choose-simulation"];
            var options = DesktopLaunchOptions.Parse(chooseSimulation ? [] : desktop.Args ?? []);
            var window = CreateMainWindow(new ManifestService());
            var startup = ((MainWindowViewModel)window.DataContext!).Startup;
            startup.ConfigureProfiles(new ProfileLaunch(options));
            if (chooseSimulation) startup.UseSimulation = true;
            if (options.Executable == null) startup.CheckSimulation = window.CheckSimulationAsync;
            desktop.MainWindow = window;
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
