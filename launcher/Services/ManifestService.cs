using System;
using System.IO;
using System.Linq;
using System.Text.Json;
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
        try
        {
            using var stream = File.OpenRead(_manifestPath);
            var manifest = JsonSerializer.Deserialize<LauncherManifest>(stream);
            if (manifest is null || string.IsNullOrWhiteSpace(manifest.AppName)
                || string.IsNullOrWhiteSpace(manifest.Subtitle)
                || string.IsNullOrWhiteSpace(manifest.Organization)
                || string.IsNullOrWhiteSpace(manifest.Version)
                || !IsValidGroup(manifest.Leadership)
                || !manifest.Leadership.HasMembers
                || manifest.Groups is not { Count: > 0 }
                || manifest.Groups.Any(group => !IsValidGroup(group))
                || (manifest.AdditionalParticipants is { } additional && !IsValidGroup(additional)))
            {
                return (null, "В launcher.manifest.json должны быть заполнены название, подзаголовок, организация, версия и состав команды.");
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

    private static bool IsValidGroup(TeamGroup? group) =>
        group is { Members: not null, Responsibilities: not null }
        && group.Responsibilities.All(item => !string.IsNullOrWhiteSpace(item?.Text))
        && !string.IsNullOrWhiteSpace(group.Title)
        && (group.HasMembers || group.HasSummary)
        && group.Members.All(member => member is not null && !string.IsNullOrWhiteSpace(member.Name));
}
