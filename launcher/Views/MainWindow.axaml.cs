using System;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Data.Converters;
using Avalonia.Input;
using Avalonia.Interactivity;
using Avalonia.Media;

namespace OperatorComplex.Launcher.Views;

public partial class MainWindow : Window
{
    private const double TwoColumnWidth = 630;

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
