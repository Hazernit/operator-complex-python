using System;
using Avalonia.Controls;

namespace OperatorComplex.Launcher.Views;

public partial class MainWindow : Window
{
    private const double TwoColumnWidth = 630;

    public MainWindow()
    {
        InitializeComponent();
    }

    private void OnGroupPanelSizeChanged(object? sender, SizeChangedEventArgs args)
    {
        if (sender is WrapPanel panel && args.WidthChanged && args.NewSize.Width > 0)
        {
            var width = args.NewSize.Width;
            panel.ItemWidth = width >= TwoColumnWidth ? Math.Floor((width - panel.ItemSpacing) / 2) : width;
        }
    }
}
