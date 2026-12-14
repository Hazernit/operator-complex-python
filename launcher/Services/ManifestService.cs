using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using OperatorComplex.Launcher.Models;

namespace OperatorComplex.Launcher.Services;

public sealed class ManifestService
{
    private readonly string _manifestPath;

    public ManifestService(string? manifestPath = null)
    {
        _manifestPath = manifestPath ?? Path.Combine(AppContext.BaseDirectory, "launcher.manifest.json");
    }

    public (LauncherManifest? Manifest, string? ErrorMessage) LoadManifest()
    {
        var (manifest, error) = ReadManifest();
        if (manifest is null)
        {
            return (null, error);
        }

        var result = CheckApplication(manifest);
        if (result.Outcome == CheckOutcome.Passed)
        {
            result = CheckTeam(manifest);
        }

        return result.Outcome == CheckOutcome.Passed ? (manifest, null) : (null, result.Message);
    }

    public IReadOnlyList<StartupCheck> CreateStartupChecks(Action<LauncherManifest> onValidated)
    {
        // All checks in one attempt use the same snapshot. A retry always reopens the file.
        LauncherManifest? snapshot = null;
        return
        [
            new("Чтение манифеста", async token =>
            {
                var (manifest, error) = await Task.Run(ReadManifest, token).WaitAsync(token);
                token.ThrowIfCancellationRequested();
                snapshot = manifest;
                return manifest is null ? CheckResult.Failure(error!) : CheckResult.Passed;
            }),
            new("Данные приложения", _ => Task.FromResult(CheckApplication(snapshot!))),
            new("Состав команды", async token =>
            {
                var result = await Task.Run(() => CheckTeam(snapshot!), token);
                token.ThrowIfCancellationRequested();
                if (result.Outcome == CheckOutcome.Passed)
                {
                    onValidated(snapshot!);
                }

                return result;
            }),
        ];
    }

    private (LauncherManifest? Manifest, string? ErrorMessage) ReadManifest()
    {
        try
        {
            using var stream = File.OpenRead(_manifestPath);
            var manifest = JsonSerializer.Deserialize<LauncherManifest>(stream);
            if (manifest is null)
            {
                return (null, "Файл launcher.manifest.json не содержит данных приложения.");
            }

            return (manifest, null);
        }
        catch (Exception error) when (error is FileNotFoundException or DirectoryNotFoundException)
        {
            return (null, "Файл launcher.manifest.json не найден. Восстановите его рядом с Launcher.");
        }
        catch (JsonException)
        {
            return (null, "Файл launcher.manifest.json содержит некорректный JSON.");
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            return (null, "Не удалось прочитать launcher.manifest.json. Проверьте права доступа к файлу.");
        }
    }

    private static CheckResult CheckApplication(LauncherManifest manifest) =>
        string.IsNullOrWhiteSpace(manifest.AppName) || string.IsNullOrWhiteSpace(manifest.Subtitle)
        || string.IsNullOrWhiteSpace(manifest.Organization) || string.IsNullOrWhiteSpace(manifest.Version)
            ? CheckResult.Failure("В launcher.manifest.json должны быть заполнены название, подзаголовок, организация и версия.")
            : CheckResult.Passed;

    private static CheckResult CheckTeam(LauncherManifest manifest) =>
        !IsValidGroup(manifest.Leadership) || !manifest.Leadership.HasMembers
        || manifest.Groups is not { Count: > 0 } || manifest.Groups.Any(group => !IsValidGroup(group))
        || (manifest.AdditionalParticipants is { } additional && !IsValidGroup(additional))
            ? CheckResult.Failure("В launcher.manifest.json должны быть заполнены данные руководства и состав команды.")
            : CheckResult.Passed;

    private static bool IsValidGroup(TeamGroup? group) =>
        group is { Members: not null, Responsibilities: not null }
        && group.Responsibilities.All(item => !string.IsNullOrWhiteSpace(item?.Text))
        && !string.IsNullOrWhiteSpace(group.Title)
        && (group.HasMembers || group.HasSummary)
        && group.Members.All(member => member is not null && !string.IsNullOrWhiteSpace(member.Name));
}
