using System;
using System.Threading;
using Avalonia;

namespace OperatorComplex.Launcher;

sealed class Program
{
    // Initialization code. Don't use any Avalonia, third-party APIs or any
    // SynchronizationContext-reliant code before AppMain is called: things aren't initialized
    // yet and stuff might break.
    [STAThread]
    public static int Main(string[] args)
    {
        try
        {
            return args switch
            {
                ["--runtime-host", "desktop" or "simulation", var seconds] =>
                    Services.RuntimeHost.RunAsync(args[1], seconds).GetAwaiter().GetResult(),
                ["--verify-bundle"] => LauncherChecks.VerifyBundle(),
                ["--check-environment"] => LauncherChecks.CheckEnvironment(),
                ["--smoke-test"] => LauncherChecks.SmokeTest(),
                _ => RunInteractive(args),
            };
        }
        catch (ArgumentException error)
        {
            Console.Error.WriteLine(error.Message);
            return 2;
        }
    }

    private static int RunInteractive(string[] args)
    {
        using var instance = new Mutex(initiallyOwned: false, "OperatorComplex.Launcher", new NamedWaitHandleOptions
        {
            CurrentUserOnly = true,
            CurrentSessionOnly = false,
        });
        try
        {
            if (!instance.WaitOne(0))
            {
                Console.Error.WriteLine("Launcher уже открыт.");
                return 4;
            }
        }
        catch (AbandonedMutexException)
        {
            // The previous Launcher terminated and this process now owns the mutex.
        }

        try
        {
            return BuildAvaloniaApp().StartWithClassicDesktopLifetime(args);
        }
        finally
        {
            instance.ReleaseMutex();
        }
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
