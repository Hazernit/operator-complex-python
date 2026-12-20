using System;
using System.IO;
using System.Linq;
using System.Threading;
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
    public static int CheckEnvironment()
    {
        var report = RuntimePreparation.Current().InspectAsync(CancellationToken.None).GetAwaiter().GetResult();
        Console.WriteLine(report.Heading);
        Console.WriteLine(report.Details);
        return !report.Ready ? 1 : report.ConfirmGraphics ? 2 : 0;
    }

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

            if (!OperatingSystem.IsLinux())
            {
                var profiles = new ProfileLaunch(DesktopLaunchOptions.Parse([]));
                var result = profiles.StartAsync(true, (_, _) => { }, CancellationToken.None).GetAwaiter().GetResult();
                Require(result == DesktopStartStatus.SimulationUnavailable &&
                    profiles.MissingSimulation is { } reason && reason.Contains("Ubuntu") && reason.Contains("Desktop"),
                    "The unsupported local provider must explain the available Desktop option.");
            }

            AppBuilder.Configure<App>()
                .WithInterFont()
                .UseHeadless(new AvaloniaHeadlessPlatformOptions())
                .SetupWithoutStarting();
            VerifyThemeContrast();

            var logPath = Path.Combine(Path.GetTempPath(), $"launcher-smoke-{Guid.NewGuid():N}.log");
            var window = new MainWindow { DataContext = new MainWindowViewModel(service, new StartupLog(logPath)) };
            try
            {
                window.Show();
                Dispatcher.UIThread.RunJobs();
                var button = window.FindControl<Button>("StartButton")!;
                Require(window.FindControl<TextBlock>("AppNameText")!.Text == manifest.AppName.ToUpperInvariant(),
                    "The app name did not appear in the welcome window.");
                Require(window.FindControl<TextBlock>("VersionText")!.Text == $"Khokhloma Edition · v{manifest.Version}",
                    "The desktop version did not appear in the welcome window.");
                VerifyGroups(window, manifest);
                VerifyColumnLayout(window, twoColumns: true);
                VerifyButtonStates(window, button);

                var originalWidth = button.Bounds.Width;
                window.Width = 1600;
                Dispatcher.UIThread.RunJobs();
                VerifyColumnLayout(window, twoColumns: true);
                Require(button.Bounds.Width > originalWidth, "The launch button did not expand with the window.");

                window.Width = window.MinWidth;
                window.Height = window.MinHeight;
                Dispatcher.UIThread.RunJobs();
                VerifyColumnLayout(window, twoColumns: false);
                VerifyKeyboardNavigation(window, button);
            }
            finally
            {
                window.Close();
                File.Delete(logPath);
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

            Console.WriteLine("Launcher smoke test passed: group layout, contrast, button states, keyboard navigation, configuration checks and manifest error.");
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine($"Launcher smoke test failed: {error.Message}");
            return 1;
        }
    }

    private static void VerifyStartup(MainWindow window, Button button)
    {
        var viewModel = (MainWindowViewModel)window.DataContext!;
        PressKey(window, PhysicalKey.Space);
        Require(SpinWait.SpinUntil(() =>
        {
            Dispatcher.UIThread.RunJobs();
            return viewModel.StartCommand.ExecutionTask?.IsCompleted == true;
        }, TimeSpan.FromSeconds(10)), "The local checks did not finish.");
        viewModel.StartCommand.ExecutionTask!.GetAwaiter().GetResult();
        Dispatcher.UIThread.RunJobs();

        var page = window.FindControl<StartupView>("StartupPage")!;
        var bar = page.FindControl<ProgressBar>("ChecksProgress")!;
        var back = page.FindControl<Button>("BackButton")!;
        var retry = page.FindControl<Button>("RetryButton")!;
        Require(page.IsEffectivelyVisible && !button.IsEffectivelyVisible, "Space did not open the startup view.");
        Require(!viewModel.Startup.HasError && !bar.IsIndeterminate && bar.Value == viewModel.Startup.Total
            && bar.Maximum == bar.Value && page.FindControl<ItemsControl>("CheckList")!.ItemCount == bar.Maximum,
            "The progress bar does not match the completed manifest checks.");
        Require(page.FindControl<TextBlock>("StartupMessage")!.IsEffectivelyVisible
            && retry.IsEffectivelyEnabled && back.IsEffectivelyVisible && back.IsFocused,
            "Startup status, retry or keyboard focus is missing.");
        PressKey(window, PhysicalKey.Space);
        Dispatcher.UIThread.RunJobs();
        Require(!page.IsEffectivelyVisible && button.IsEffectivelyVisible && button.IsFocused,
            "Back did not return keyboard focus to the welcome screen.");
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
        Require(window.FindControl<TextBlock>("TeamCaption")!.Text == viewModel.TeamCaption,
            "The participant count or pending name notice is missing.");

        var labels = window.GetVisualDescendants().OfType<TextBlock>()
            .Where(block => block.IsEffectivelyVisible).Select(block => block.Text).ToHashSet();
        foreach (var group in viewModel.Groups.Prepend(manifest.Leadership))
        {
            Require(labels.Contains(group.Title) && (string.IsNullOrEmpty(group.TitleEn) || labels.Contains(group.TitleEn)),
                "A group title or its translation is missing.");
            foreach (var member in group.Members)
            {
                Require(labels.Contains(member.Name) && (string.IsNullOrEmpty(member.Role) || labels.Contains(member.Role)),
                    "A team member or role is missing.");
            }
        }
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
        if (twoColumns)
        {
            for (var index = 1; index < panel.Children.Count; index += 2)
            {
                var left = panel.Children[index - 1].Bounds;
                var right = panel.Children[index].Bounds;
                Require(left.Y == right.Y && left.Size == right.Size, "Cards in a row must have equal sizes.");
            }
        }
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
        Require(!window.FindControl<StartupView>("StartupPage")!.IsVisible,
            "Releasing the pointer outside the start button triggered launch.");
    }

    private static void VerifyKeyboardNavigation(MainWindow window, Button button)
    {
        var scroll = window.FindControl<ScrollViewer>("WelcomeScroll")!;
        PressKey(window, PhysicalKey.Tab);
        Require(window.FindControl<Button>("EnvironmentButton")!.IsFocused,
            "Tab did not focus the Simulation environment check.");
        PressKey(window, PhysicalKey.Tab);
        Require(scroll.IsFocused, "Tab did not focus the welcome content.");
        Require(scroll.Viewport.Height > 0, "The welcome content has no visible viewport.");

        var maximumOffset = Math.Max(0, scroll.Extent.Height - scroll.Viewport.Height);
        var pageCount = (int)Math.Ceiling(maximumOffset / scroll.Viewport.Height);
        for (var page = 0; page < pageCount; page++)
        {
            PressKey(window, PhysicalKey.PageDown);
        }
        Require(Math.Abs(scroll.Offset.Y - maximumOffset) < 1,
            "Page Down did not reach the bottom of the welcome content.");
        PressKey(window, PhysicalKey.PageUp);
        Require(maximumOffset == 0 || scroll.Offset.Y < maximumOffset,
            "Page Up did not scroll the welcome content back.");

        PressKey(window, PhysicalKey.Tab);
        var desktop = window.FindControl<RadioButton>("DesktopProfile")!;
        var simulation = window.FindControl<RadioButton>("SimulationProfile")!;
        var remember = window.FindControl<CheckBox>("RememberProfile")!;
        Require(desktop.IsChecked == true && simulation.IsChecked == false,
            "The default profile must be Desktop.");
        Require(desktop.IsFocused, "Tab did not focus the profile selector.");
        PressKey(window, PhysicalKey.Tab);
        if (simulation.IsFocused)
        {
            PressKey(window, PhysicalKey.Space);
            Require(simulation.IsChecked == true && desktop.IsChecked == false,
                "Keyboard selection did not activate Simulation.");
            PressKey(window, PhysicalKey.Tab, RawInputModifiers.Shift);
            PressKey(window, PhysicalKey.Space);
            Require(desktop.IsChecked == true && simulation.IsChecked == false,
                "Keyboard selection did not restore Desktop.");
            PressKey(window, PhysicalKey.Tab);
            PressKey(window, PhysicalKey.Tab);
        }
        Require(remember.IsFocused, "Tab did not focus the profile preference.");
        PressKey(window, PhysicalKey.Tab);
        Require(button.IsEffectivelyEnabled && button.IsFocused, "Tab did not focus the start button.");
        var focusRing = button.GetVisualDescendants().OfType<Border>().SingleOrDefault(border => border.Name == "FocusRing");
        Require(focusRing?.IsEffectivelyVisible == true && !button.ClipToBounds && button.FocusAdorner is null,
            "The start button must show one unclipped keyboard focus ring.");

        PressKey(window, PhysicalKey.Tab, RawInputModifiers.Shift);
        Require(remember.IsFocused, "Shift+Tab did not return to the profile preference.");
        PressKey(window, PhysicalKey.Tab);
        VerifyStartup(window, button);
    }

    private static void PressKey(MainWindow window, PhysicalKey key, RawInputModifiers modifiers = RawInputModifiers.None)
    {
        window.KeyPressQwerty(key, modifiers);
        window.KeyReleaseQwerty(key, modifiers);
        Dispatcher.UIThread.RunJobs();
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

        RequireContrast("Gold", "Background", 3);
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
