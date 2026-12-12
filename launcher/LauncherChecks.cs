using System;
using System.IO;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Headless;
using Avalonia.Input;
using Avalonia.Input.Raw;
using Avalonia.Threading;
using OperatorComplex.Launcher.Services;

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
                Require(window.FindControl<ItemsControl>("TeamList")!.ItemCount == manifest.Team.Count,
                    "The welcome window did not load the team list.");
                Require(window.FindControl<TextBlock>("DemoTeamText")!.IsVisible == manifest.IsDemoTeam,
                    "The team preview label does not match the manifest.");
                Require(button.IsEffectivelyEnabled && button.Focus(), "The start button is not keyboard focusable.");

                window.KeyPressQwerty(PhysicalKey.Space, RawInputModifiers.None);
                window.KeyReleaseQwerty(PhysicalKey.Space, RawInputModifiers.None);
                Dispatcher.UIThread.RunJobs();
                var status = window.FindControl<TextBlock>("LaunchStatusText")!;
                Require(status.IsVisible && !string.IsNullOrWhiteSpace(status.Text),
                    "Keyboard activation did not show the launch status.");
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

            Console.WriteLine("Launcher smoke test passed: welcome window, keyboard activation, and manifest error.");
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine($"Launcher smoke test failed: {error.Message}");
            return 1;
        }
    }

    private static void Require(bool condition, string message)
    {
        if (!condition)
        {
            throw new InvalidOperationException(message);
        }
    }
}
