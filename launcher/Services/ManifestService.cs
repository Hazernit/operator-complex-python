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
                || manifest.Team is not { Count: > 0 }
                || manifest.Team.Any(member => member is null
                    || string.IsNullOrWhiteSpace(member.FullName)
                    || string.IsNullOrWhiteSpace(member.Role)))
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
}
