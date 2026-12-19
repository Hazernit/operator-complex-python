using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using OperatorComplex.Launcher.Services;

namespace OperatorComplex.Launcher.ViewModels;

public enum StepState { Pending, Running, Passed, Warning, Failed, Cancelled, Skipped }

public sealed record StartupStep(string Title, StepState State = StepState.Pending, string? Detail = null)
{
    public bool IsPassed => State == StepState.Passed;
    public bool IsWarning => State == StepState.Warning;
    public bool IsFailed => State == StepState.Failed;
    public bool IsRunning => State == StepState.Running;
    public bool IsCancelled => State == StepState.Cancelled;
    public string Label => State switch
    {
        StepState.Running => "Проверка",
        StepState.Passed => "Пройдено",
        StepState.Warning => "Внимание",
        StepState.Failed => "Ошибка",
        StepState.Cancelled => "Отменено",
        StepState.Skipped => "Пропущено",
        _ => "Ожидание",
    };
}

public sealed partial class StartupViewModel : ViewModelBase
{
    private readonly IReadOnlyList<StartupCheck> _checks;
    private readonly StartupLog _log;
    private readonly Func<CancellationToken, Task<DesktopStartStatus>>? _launchDesktop;
    private CancellationTokenSource? _attempt;

    public event Action? DesktopReady;

    public StartupViewModel(IReadOnlyList<StartupCheck> checks, StartupLog log,
        Func<CancellationToken, Task<DesktopStartStatus>>? launchDesktop = null)
    {
        if (checks.Count == 0)
        {
            throw new ArgumentException("At least one startup check is required.", nameof(checks));
        }

        _checks = checks;
        _log = log;
        _launchDesktop = launchDesktop;
        RetryCommand = new AsyncRelayCommand(RunAsync, () => !IsRunning);
        BackCommand = new RelayCommand(BackOrCancel);
    }

    public ObservableCollection<StartupStep> Steps { get; } = [];
    public int Total => _checks.Count;
    public IAsyncRelayCommand RetryCommand { get; }
    public IRelayCommand BackCommand { get; }

    [ObservableProperty]
    public partial bool IsVisible { get; private set; }

    [ObservableProperty]
    [NotifyCanExecuteChangedFor(nameof(RetryCommand))]
    [NotifyPropertyChangedFor(nameof(BackLabel))]
    public partial bool IsRunning { get; private set; }

    [ObservableProperty]
    public partial bool IsWaitingForDesktop { get; private set; }

    [ObservableProperty]
    [NotifyPropertyChangedFor(nameof(ProgressText))]
    public partial int Completed { get; private set; }

    [ObservableProperty]
    public partial string Heading { get; private set; } = string.Empty;

    [ObservableProperty]
    public partial string Message { get; private set; } = string.Empty;

    [ObservableProperty]
    public partial bool HasError { get; private set; }

    [ObservableProperty]
    public partial string? LogNotice { get; private set; }

    public string ProgressText => $"Выполнено {Completed} из {Total}";
    public string BackLabel => IsRunning ? "_Отмена" : "_Назад";

    internal async Task RunAsync()
    {
        if (_attempt is not null)
        {
            return;
        }

        using var attempt = new CancellationTokenSource();
        _attempt = attempt;
        IsRunning = true;
        HasError = false;
        LogNotice = null;
        Message = string.Empty;
        Completed = 0;
        Steps.Clear();
        foreach (var check in _checks)
        {
            Steps.Add(new StartupStep(check.Title));
        }

        IsVisible = true;
        var ready = false;
        string? launchOutcome = null;
        try
        {
            for (var i = 0; i < _checks.Count; i++)
            {
                var check = _checks[i];
                Heading = check.Title;
                Steps[i] = new(check.Title, StepState.Running);
                attempt.Token.ThrowIfCancellationRequested();
                var result = await check.RunAsync(attempt.Token);
                attempt.Token.ThrowIfCancellationRequested();
                if (result.Outcome is not (CheckOutcome.Passed or CheckOutcome.Warning))
                {
                    StopAtCurrentStep(StepState.Failed, result.Message ?? "Не удалось выполнить проверку.");
                    return;
                }

                var state = result.Outcome == CheckOutcome.Warning ? StepState.Warning : StepState.Passed;
                Steps[i] = new(check.Title, state, result.Message);
                Completed++;
            }

            if (_launchDesktop is null)
            {
                Heading = "Проверка завершена";
                Message = "Точка входа Desktop не задана. Здесь можно проверить конфигурацию. Откройте основное приложение обычным способом.";
            }
            else
            {
                Heading = "Ожидаем готовности Desktop";
                IsWaitingForDesktop = true;
                var status = await _launchDesktop(attempt.Token);
                ready = status == DesktopStartStatus.Ready;
                if (ready)
                {
                    launchOutcome = "ready";
                    Heading = "Desktop готов";
                }
                else
                {
                    (launchOutcome, var message) = status switch
                    {
                        DesktopStartStatus.ExecutableMissing => ("missing-desktop", "Файл запуска Desktop не найден."),
                        DesktopStartStatus.BundleMissing => ("missing-bundle", "Комплект Desktop не найден. Распакуйте Desktop и Launcher из одного выпуска в общую папку."),
                        DesktopStartStatus.AlreadyRunning => ("desktop-running", "Desktop уже открыт. Переключитесь в его окно или закройте его перед повтором."),
                        DesktopStartStatus.ExitedBeforeReady => ("early-exit", "Desktop завершился до открытия окна. Проверьте ресурсы комплекта и журнал Desktop."),
                        DesktopStartStatus.TimedOut => ("timeout", "Desktop не подтвердил готовность за отведённое время. Попробуйте ещё раз."),
                        DesktopStartStatus.StopFailed => ("stop-failed", "Не удалось завершить предыдущий запуск. Закройте его перед перезапуском Launcher."),
                        _ => ("start-failed", "Не удалось запустить Desktop. Проверьте локальный файл запуска и повторите попытку."),
                    };
                    StopAtCurrentStep(StepState.Failed, message);
                }
            }
        }
        catch (OperationCanceledException) when (attempt.IsCancellationRequested)
        {
            StopAtCurrentStep(StepState.Cancelled, "Вы можете начать запуск заново или вернуться к приветственному окну.");
        }
        catch (Exception)
        {
            StopAtCurrentStep(StepState.Failed, "Инициализация прервана. Попробуйте ещё раз.");
        }
        finally
        {
            IsWaitingForDesktop = false;
            var outcome = launchOutcome ?? (attempt.IsCancellationRequested ? "cancelled" : HasError ? "failed"
                : Steps.Any(step => step.IsWarning) ? "warning" : "checked");
            try
            {
                var logged = await _log.WriteAsync(Completed, Total, outcome);
                LogNotice = !logged ? "Не удалось записать журнал проверки."
                    : HasError ? $"Журнал проверки: {_log.FilePath}" : null;
            }
            finally
            {
                _attempt = null;
                IsRunning = false;
            }
        }

        if (ready) DesktopReady?.Invoke();
    }

    public void Cancel() => _attempt?.Cancel();

    private void BackOrCancel()
    {
        if (IsRunning)
        {
            Cancel();
        }
        else
        {
            IsVisible = false;
        }
    }

    private void StopAtCurrentStep(StepState state, string message)
    {
        if (Completed < Steps.Count)
        {
            Steps[Completed] = new(_checks[Completed].Title, state);
            for (var i = Completed + 1; i < Steps.Count; i++)
            {
                Steps[i] = new(_checks[i].Title, StepState.Skipped);
            }
        }

        HasError = state == StepState.Failed;
        if (!HasError) Heading = "Запуск отменён";
        Message = message;
    }
}
