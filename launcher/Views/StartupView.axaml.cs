using Avalonia.Controls;
using Avalonia.Input;
using Avalonia.Threading;
using OperatorComplex.Launcher.ViewModels;

namespace OperatorComplex.Launcher.Views;

public partial class StartupView : UserControl
{
    public StartupView()
    {
        InitializeComponent();
        ResultNotice.PropertyChanged += (_, args) =>
        {
            if (args.Property != IsVisibleProperty || !IsVisible)
            {
                return;
            }

            if (!ResultNotice.IsVisible)
            {
                Dispatcher.UIThread.Post(FocusBackButton, DispatcherPriority.Loaded);
            }
            else if (DataContext is MainWindowViewModel { Startup.HasError: true })
            {
                Dispatcher.UIThread.Post(() => ResultNotice.BringIntoView(), DispatcherPriority.Loaded);
            }
        };
    }

    internal void FocusBackButton()
    {
        StartupScroll.ScrollToHome();
        BackButton.Focus(NavigationMethod.Tab);
    }
}
