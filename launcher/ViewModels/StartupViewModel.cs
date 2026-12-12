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
    private CancellationTokenSource? _attempt;

    public StartupViewModel(IReadOnlyList<StartupCheck> checks, StartupLog log)
    {
        if (checks.Count == 0)
        {
            throw new ArgumentException("At least one startup check is required.", nameof(checks));
        }

        _checks = checks;
        _log = log;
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

            Heading = "Проверка завершена";
            Message = "В этой версии Launcher можно проверить конфигурацию. Откройте основное приложение привычным способом.";
        }
        catch (OperationCanceledException) when (attempt.IsCancellationRequested)
        {
            StopAtCurrentStep(StepState.Cancelled, "Вы можете начать проверку заново или вернуться к приветственному окну.");
        }
        catch (Exception)
        {
            StopAtCurrentStep(StepState.Failed, "Проверка прервана. Попробуйте ещё раз.");
        }
        finally
        {
            var outcome = attempt.IsCancellationRequested ? "cancelled" : HasError ? "failed"
                : Steps.Any(step => step.IsWarning) ? "warning" : "checked";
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
        Steps[Completed] = new(_checks[Completed].Title, state);
        for (var i = Completed + 1; i < Steps.Count; i++)
        {
            Steps[i] = new(_checks[i].Title, StepState.Skipped);
        }

        HasError = state == StepState.Failed;
        Heading = HasError ? _checks[Completed].Title : "Проверка отменена";
        Message = message;
    }
}
