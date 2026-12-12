using Avalonia;
using System;

namespace OperatorComplex.Launcher;

sealed class Program
{
    // Initialization code. Don't use any Avalonia, third-party APIs or any
    // SynchronizationContext-reliant code before AppMain is called: things aren't initialized
    // yet and stuff might break.
    [STAThread]
    public static int Main(string[] args)
    {
        return args switch
        {
            ["--verify-bundle"] => LauncherChecks.VerifyBundle(),
            ["--smoke-test"] => LauncherChecks.SmokeTest(),
            _ => BuildAvaloniaApp().StartWithClassicDesktopLifetime(args),
        };
    }

    // Avalonia configuration, don't remove; also used by visual designer.
    public static AppBuilder BuildAvaloniaApp()
        => AppBuilder.Configure<App>()
            .UsePlatformDetect()
#if DEBUG
            .WithDeveloperTools()
#endif
            .WithInterFont()
            .LogToTrace();
}
