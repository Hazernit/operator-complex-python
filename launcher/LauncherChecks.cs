using System;
using System.IO;
using System.Linq;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Headless;
using Avalonia.Input;
using Avalonia.Input.Raw;
using Avalonia.Media;
using Avalonia.Styling;
using Avalonia.Threading;
using Avalonia.VisualTree;
using OperatorComplex.Launcher.Models;
using OperatorComplex.Launcher.Services;
using OperatorComplex.Launcher.ViewModels;
using OperatorComplex.Launcher.Views;

namespace OperatorComplex.Launcher;

internal static class LauncherChecks
{
    public static int VerifyBundle()
    {
        var (manifest, error) = new ManifestService().LoadManifest();
        if (manifest is null)
        {
            Console.Error.WriteLine(error);
            return 1;
        }

        Console.WriteLine($"Launcher bundle verified: {manifest.AppName} {manifest.Version}");
        return 0;
    }

    public static int SmokeTest()
    {
        try
        {
            var service = new ManifestService();
            var (manifest, error) = service.LoadManifest();
            if (manifest is null)
            {
                throw new InvalidOperationException(error ?? "The bundled manifest could not be loaded.");
            }

            AppBuilder.Configure<App>()
                .WithInterFont()
                .UseHeadless(new AvaloniaHeadlessPlatformOptions())
                .SetupWithoutStarting();
            VerifyThemeContrast();

            var window = App.CreateMainWindow(service);
            try
            {
                window.Show();
                Dispatcher.UIThread.RunJobs();
                var button = window.FindControl<Button>("StartButton")!;
                Require(window.FindControl<TextBlock>("AppNameText")!.Text == manifest.AppName,
                    "The app name did not appear in the welcome window.");
                Require(window.FindControl<TextBlock>("VersionText")!.Text == $"Версия приложения {manifest.Version}",
                    "The desktop version did not appear in the welcome window.");
                VerifyGroups(window, manifest);
                VerifyColumnLayout(window, twoColumns: true);
                VerifyButtonStates(window, button);
                var scroll = window.FindControl<ScrollViewer>("WelcomeScroll")!;
                var oldFocusable = scroll.Focusable;
                scroll.Focusable = true;
                Require(scroll.Focus(), "Could not move focus before testing Tab.");
                window.KeyPressQwerty(PhysicalKey.Tab, RawInputModifiers.None);
                window.KeyReleaseQwerty(PhysicalKey.Tab, RawInputModifiers.None);
                scroll.Focusable = oldFocusable;
                Dispatcher.UIThread.RunJobs();
                Require(button.IsEffectivelyEnabled && button.IsFocused, "Tab did not focus the start button.");
                var focusRing = button.GetVisualDescendants().OfType<Border>().SingleOrDefault(border => border.Name == "FocusRing");
                Require(focusRing?.IsEffectivelyVisible == true, "The keyboard focus ring is not visible.");

                window.KeyPressQwerty(PhysicalKey.Space, RawInputModifiers.None);
                window.KeyReleaseQwerty(PhysicalKey.Space, RawInputModifiers.None);
                Dispatcher.UIThread.RunJobs();
                var status = window.FindControl<TextBlock>("LaunchStatusText")!;
                Require(status.IsVisible && !string.IsNullOrWhiteSpace(status.Text),
                    "Keyboard activation did not show the launch status.");

                window.Width = window.MinWidth;
                window.Height = window.MinHeight;
                Dispatcher.UIThread.RunJobs();
                VerifyColumnLayout(window, twoColumns: false);
                Require(button.IsEffectivelyVisible && button.Bounds.Width > 0,
                    "The start button is not visible at the minimum window size.");
            }
            finally
            {
                window.Close();
            }

            var missingPath = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N"), "launcher.manifest.json");
            var errorWindow = App.CreateMainWindow(new ManifestService(missingPath));
            try
            {
                errorWindow.Show();
                Dispatcher.UIThread.RunJobs();
                var errorText = errorWindow.FindControl<TextBlock>("ErrorText")!;
                Require(errorText.IsEffectivelyVisible && !string.IsNullOrWhiteSpace(errorText.Text),
                    "Missing manifest error did not appear.");
                Require(errorWindow.FindControl<TextBlock>("ErrorTitle")!.IsEffectivelyVisible,
                    "The manifest error has no visible text label.");
                var disabled = errorWindow.FindControl<Button>("StartButton")!;
                Require(!disabled.IsEffectivelyEnabled, "The start button stayed enabled without a manifest.");
                Require(HasColor(disabled.Background, "KhokhlomaDisabled") && HasColor(disabled.Foreground, "KhokhlomaOnDisabled"),
                    "The disabled start button has incorrect colors.");
            }
            finally
            {
                errorWindow.Close();
            }

            Console.WriteLine("Launcher smoke test passed: group layout, contrast, button states, keyboard focus, and manifest error.");
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine($"Launcher smoke test failed: {error.Message}");
            return 1;
        }
    }

    private static void VerifyGroups(MainWindow window, LauncherManifest manifest)
    {
        var lead = window.FindControl<ContentControl>("LeadershipCard")?.Content as TeamGroup;
        var groups = window.FindControl<ItemsControl>("GroupList")!;
        var displayedGroupCount = manifest.Groups.Count + (manifest.AdditionalParticipants is null ? 0 : 1);
        var viewModel = (MainWindowViewModel)window.DataContext!;

        Require(lead?.Title == manifest.Leadership.Title && lead.HasMembers, "The leadership block did not load.");
        Require(groups.ItemCount == displayedGroupCount, "The welcome window did not load all team groups.");
        Require(window.FindControl<TextBlock>("DemoTeamText")!.IsVisible == manifest.IsDemoTeam,
            "The team preview label does not match the manifest.");
        Require(window.FindControl<TextBlock>("PendingNamesText")!.IsVisible == viewModel.HasPendingNames,
            "The pending name notice does not match the manifest.");
    }

    private static void VerifyColumnLayout(MainWindow window, bool twoColumns)
    {
        var panel = window.FindControl<ItemsControl>("GroupList")!.ItemsPanelRoot as WrapPanel;
        Require(panel is not null && panel.Bounds.Width > 0 && panel.ItemWidth > 0,
            "The team group panel did not size its items.");
        if (panel!.Children.Count < 2)
        {
            return;
        }

        var first = panel.Children[0].Bounds;
        var second = panel.Children[1].Bounds;
        var expectedLayout = twoColumns ? second.X > first.X && second.Y == first.Y : second.Y > first.Y;
        Require(expectedLayout,
            twoColumns ? "The default window must display two columns." : "The minimum window must display one column.");
    }

    private static void VerifyButtonStates(MainWindow window, Button button)
    {
        Require(HasColor(button.Background, "KhokhlomaAction") && HasColor(button.Foreground, "KhokhlomaOnAction"),
            "The primary button colors did not load.");
        var target = button.TranslatePoint(new Point(button.Bounds.Width / 2, button.Bounds.Height / 2), window)
            ?? throw new InvalidOperationException("The start button is outside the visual tree.");
        window.MouseMove(target, RawInputModifiers.None);
        Dispatcher.UIThread.RunJobs();
        Require(HasColor(button.Background, "KhokhlomaActionHover"), "The primary button hover color did not apply.");

        window.MouseDown(target, MouseButton.Left, RawInputModifiers.None);
        Dispatcher.UIThread.RunJobs();
        Require(HasColor(button.Background, "KhokhlomaActionPressed"), "The primary button pressed color did not apply.");
        var outside = new Point(2, 2);
        window.MouseMove(outside, RawInputModifiers.LeftMouseButton);
        window.MouseUp(outside, MouseButton.Left, RawInputModifiers.None);
        Dispatcher.UIThread.RunJobs();
        Require(!window.FindControl<TextBlock>("LaunchStatusText")!.IsVisible,
            "Releasing the pointer outside the start button triggered launch.");
    }

    private static void VerifyThemeContrast()
    {
        var textPairs = new (string Foreground, string Background)[]
        {
            ("Text", "Background"), ("Text", "Surface"), ("Text", "LeadSurface"),
            ("MutedText", "Background"), ("MutedText", "Surface"), ("MutedText", "LeadSurface"),
            ("Gold", "Background"), ("Gold", "Surface"), ("Gold", "LeadSurface"),
            ("OnAction", "Action"), ("OnAction", "ActionHover"), ("OnAction", "ActionPressed"),
            ("OnDisabled", "Disabled"), ("WarningText", "Background"),
            ("ErrorText", "ErrorSurface"), ("SuccessText", "Surface"),
        };
        foreach (var (foreground, background) in textPairs)
        {
            RequireContrast(foreground, background, 4.5);
        }

        RequireContrast("ActionBorder", "Surface", 3);
        RequireContrast("Gold", "Surface", 3);
        RequireContrast("DisabledBorder", "Surface", 3);
        RequireContrast("ErrorBorder", "ErrorSurface", 3);
    }

    private static void RequireContrast(string foreground, string background, double minimum)
    {
        var a = RelativeLuminance(ThemeColor("Khokhloma" + foreground));
        var b = RelativeLuminance(ThemeColor("Khokhloma" + background));
        var ratio = (Math.Max(a, b) + 0.05) / (Math.Min(a, b) + 0.05);
        Require(ratio >= minimum, $"{foreground} on {background}: contrast {ratio:F2}:1, expected at least {minimum:F1}:1.");
    }

    private static double RelativeLuminance(Color color)
    {
        static double Linearize(byte channel)
        {
            var srgb = channel / 255.0;
            return srgb <= 0.04045 ? srgb / 12.92 : Math.Pow((srgb + 0.055) / 1.055, 2.4);
        }

        return 0.2126 * Linearize(color.R) + 0.7152 * Linearize(color.G) + 0.0722 * Linearize(color.B);
    }

    private static bool HasColor(IBrush? brush, string key) => brush is ISolidColorBrush solid && solid.Color == ThemeColor(key);

    private static Color ThemeColor(string key)
    {
        if (Application.Current!.TryGetResource(key, ThemeVariant.Dark, out var value) && value is ISolidColorBrush brush)
        {
            return brush.Color;
        }

        throw new InvalidOperationException($"Theme brush {key} is missing.");
    }

    private static void Require(bool condition, string message)
    {
        if (!condition)
        {
            throw new InvalidOperationException(message);
        }
    }
}
