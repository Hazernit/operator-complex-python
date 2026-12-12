using System;
using System.IO;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Headless;
using Avalonia.Input;
using Avalonia.Input.Raw;
using Avalonia.Threading;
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
                Require(button.IsEffectivelyEnabled && button.Focus(), "The start button is not keyboard focusable.");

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
                Require(!errorWindow.FindControl<Button>("StartButton")!.IsEffectivelyEnabled,
                    "The start button stayed enabled without a manifest.");
            }
            finally
            {
                errorWindow.Close();
            }

            Console.WriteLine("Launcher smoke test passed: group layout, keyboard activation, and manifest error.");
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

    private static void Require(bool condition, string message)
    {
        if (!condition)
        {
            throw new InvalidOperationException(message);
        }
    }
}
