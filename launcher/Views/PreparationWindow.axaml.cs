using System;
using System.Threading;
using System.Threading.Tasks;
using Avalonia.Controls;
using Avalonia.Input;
using Avalonia.Interactivity;
using OperatorComplex.Launcher.Services;

namespace OperatorComplex.Launcher.Views;

public partial class PreparationWindow : Window
{
    private readonly CancellationTokenSource lifetime = new();
    private RuntimePreparation service = null!;
    private EnvironmentReport? report;
    private bool busy;
    private bool applying;

    public PreparationWindow()
    {
        InitializeComponent();
        (HostHelp.Content, HostHelp.NavigateUri) = OperatingSystem.IsWindows()
            ? ("Графика WSL", new Uri("https://learn.microsoft.com/windows/wsl/tutorials/gui-apps"))
            : OperatingSystem.IsMacOS() ? ("Настройка Lima", new Uri("https://lima-vm.io/docs/"))
            : ("Графика Gazebo", new Uri("https://gazebosim.org/docs/harmonic/troubleshooting/"));
        Opened += (_, _) => BackButton.Focus(NavigationMethod.Tab);
        AddHandler(KeyDownEvent, (_, args) =>
        {
            if (args.Key != Key.Escape) return;
            args.Handled = true;
            if (!applying) Close(PreparationChoice.Back);
        }, RoutingStrategies.Tunnel);
        Closing += (_, args) =>
        {
            if (applying) args.Cancel = true;
            else lifetime.Cancel();
        };
    }

    internal Task<PreparationChoice> ShowForAsync(Window owner, RuntimePreparation preparation, EnvironmentReport? initial = null)
    {
        service = preparation;
        if (initial == null) Opened += async (_, _) => await LoadAsync(false);
        else Present(initial);
        return ShowDialog<PreparationChoice>(owner);
    }

    private void Present(EnvironmentReport value)
    {
        report = value;
        Heading.Text = value.Heading;
        Details.Text = value.Details;
        Scroller.ScrollToHome();
        Progress.IsVisible = false;
        Consent.IsChecked = false;
        Apply.IsEnabled = false;
        Consent.IsVisible = Apply.IsVisible = value.Action != PreparationAction.None;
        Agreement.Text = value.Action switch
        {
            PreparationAction.Install => "Разрешаю запросить установку перечисленных пакетов Ubuntu.",
            PreparationAction.StartWsl => "Разрешаю запустить существующую Ubuntu-24.04 в WSL.",
            PreparationAction.OpenWsl => "Открыть Linux Launcher в моём дистрибутиве Ubuntu-24.04.",
            _ => ""
        };
        Apply.Content = value.ActionLabel;
        ContinueButton.IsVisible = value.Ready;
    }

    private async Task LoadAsync(bool apply)
    {
        if (busy) return;
        var previous = report;
        var approved = Consent.IsChecked == true;
        if (apply && (!approved || previous == null || previous.Action == PreparationAction.None)) return;
        busy = true;
        applying = apply;
        BackButton.IsEnabled = !applying;
        Retry.IsEnabled = Desktop.IsEnabled = Apply.IsEnabled = false;
        Consent.IsVisible = ContinueButton.IsVisible = false;
        Consent.IsChecked = false;
        Progress.IsVisible = true;
        Heading.Text = apply ? "Проверяем подтверждённое действие" : "Проверяем среду";
        Notice.Text = apply ? "Дождитесь системного запроса и окончания операции. Установка может занять несколько минут." : "";
        try
        {
            var note = apply ? await service.ApplyAsync(previous!, approved, lifetime.Token) : "";
            var result = await service.InspectAsync(lifetime.Token);
            if (lifetime.IsCancellationRequested) return;
            Present(result);
            Notice.Text = note;
        }
        catch (OperationCanceledException) when (lifetime.IsCancellationRequested) { }
        catch (Exception)
        {
            Present(new("Не удалось проверить окружение", "Проверьте доступ к системным компонентам и повторите попытку. Можно продолжить в Desktop."));
            Notice.Text = "";
        }
        finally
        {
            busy = applying = false;
            BackButton.IsEnabled = Retry.IsEnabled = Desktop.IsEnabled = true;
        }
    }

    private void UpdateApproval(object? sender, RoutedEventArgs args)
    {
        if (Apply is not null) Apply.IsEnabled = !busy && Consent.IsChecked == true && report is { Action: not PreparationAction.None };
    }
    private void Back(object? sender, RoutedEventArgs args) { if (!applying) Close(PreparationChoice.Back); }
    private void UseDesktop(object? sender, RoutedEventArgs args) { if (!busy) Close(PreparationChoice.Desktop); }
    private void Continue(object? sender, RoutedEventArgs args)
    {
        if (!busy && report?.Ready == true) Close(PreparationChoice.Continue);
    }
    private async void Refresh(object? sender, RoutedEventArgs args) => await LoadAsync(false);
    private async void ApplyPlan(object? sender, RoutedEventArgs args) => await LoadAsync(true);
}
