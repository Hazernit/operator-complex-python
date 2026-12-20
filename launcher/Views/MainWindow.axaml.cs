using System;
using System.Threading;
using System.Threading.Tasks;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Data.Converters;
using Avalonia.Input;
using Avalonia.Interactivity;
using Avalonia.Media;
using Avalonia.Threading;
using OperatorComplex.Launcher.ViewModels;
using OperatorComplex.Launcher.Services;

namespace OperatorComplex.Launcher.Views;

public partial class MainWindow : Window
{
    private const double TwoColumnWidth = 630;
    private bool _closingAfterAttempt;

    public static readonly FuncValueConverter<string?, Geometry?> IconGeometry = new(name =>
        name is not null && Application.Current!.TryGetResource($"icon-{name}", null, out var value)
            ? value as Geometry : null);

    public static readonly FuncValueConverter<string?, string?> Uppercase = new(text => text?.ToUpperInvariant());

    public MainWindow()
    {
        InitializeComponent();
        SizeChanged += (_, args) =>
        {
            Classes.Set("compact", args.NewSize.Width < 600);
            Classes.Set("wide", args.NewSize.Width >= 1100);
            Classes.Set("short", args.NewSize.Height < 800);
        };
        StartupPage.PropertyChanged += (_, args) =>
        {
            if (args.Property == IsVisibleProperty && IsLoaded)
            {
                Dispatcher.UIThread.Post(FocusCurrentPage, DispatcherPriority.Loaded);
            }
        };
        Closing += OnClosing;
    }

    private async void OpenPreparation(object? sender, RoutedEventArgs args)
    {
        if (DataContext is not MainWindowViewModel model || model.Startup.IsRunning) return;
        var choice = await new PreparationWindow().ShowForAsync(this, RuntimePreparation.Current());
        if (choice == PreparationChoice.Desktop) model.Startup.SelectDesktopOnce();
        if (choice == PreparationChoice.Continue) model.Startup.UseSimulation = true;
    }

    internal async Task<PreparationChoice> CheckSimulationAsync(CancellationToken token)
    {
        var service = RuntimePreparation.Current();
        var report = await service.InspectAsync(token);
        token.ThrowIfCancellationRequested();
        if (report.Ready && !report.ConfirmGraphics) return PreparationChoice.Continue;
        return await new PreparationWindow().ShowForAsync(this, service, report);
    }

    private async void OnClosing(object? sender, WindowClosingEventArgs args)
    {
        if (DataContext is not MainWindowViewModel { Startup.IsRunning: true } viewModel) return;

        args.Cancel = true;
        if (_closingAfterAttempt) return;
        _closingAfterAttempt = true;
        viewModel.Startup.Cancel();
        var attempt = viewModel.StartCommand.IsRunning
            ? viewModel.StartCommand.ExecutionTask : viewModel.Startup.RetryCommand.ExecutionTask;
        if (attempt is not null) await attempt;
        if (IsVisible) Close();
    }

    private void FocusCurrentPage()
    {
        if (StartupPage.IsVisible)
        {
            StartupPage.FocusBackButton();
        }
        else
        {
            (StartButton.IsEffectivelyEnabled ? StartButton : ReloadButton).Focus(NavigationMethod.Tab);
        }
    }

    private void MinimizeWindow(object? sender, RoutedEventArgs args) => WindowState = WindowState.Minimized;

    private void OnTitleBarPointerPressed(object? sender, PointerPressedEventArgs args)
    {
        if ((OperatingSystem.IsLinux() || OperatingSystem.IsMacOS())
            && args.GetCurrentPoint(this).Properties.PointerUpdateKind == PointerUpdateKind.LeftButtonPressed)
        {
            BeginMoveDrag(args);
            args.Handled = true;
        }
    }

    private void ToggleMaximize(object? sender, RoutedEventArgs args) =>
        WindowState = WindowState == WindowState.Maximized ? WindowState.Normal : WindowState.Maximized;

    private void CloseWindow(object? sender, RoutedEventArgs args) => Close();

    private void OnGroupPanelSizeChanged(object? sender, SizeChangedEventArgs args)
    {
        if (sender is WrapPanel panel && args.WidthChanged && args.NewSize.Width > 0)
        {
            var width = args.NewSize.Width;
            panel.ItemWidth = width >= TwoColumnWidth ? Math.Floor((width - panel.ItemSpacing) / 2) : width;
        }
    }
}
