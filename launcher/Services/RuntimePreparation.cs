using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;

namespace OperatorComplex.Launcher.Services;

internal enum EnvironmentKind { Ubuntu, Windows, Mac, Other }
internal enum PreparationAction { None, Install, StartWsl, OpenWsl }
internal enum PreparationChoice { Back, Desktop, Continue }

internal sealed record EnvironmentReport(string Heading, string Details, bool Ready = false,
    PreparationAction Action = PreparationAction.None, string ApprovalKey = "", bool ConfirmGraphics = false)
{
    internal string ActionLabel => Action switch
    {
        PreparationAction.Install => "Установить пакеты",
        PreparationAction.StartWsl => "Запустить Ubuntu",
        PreparationAction.OpenWsl => "Открыть Launcher в WSL",
        _ => ""
    };
}

internal sealed class RuntimePreparation(
    ISystemTools tools, EnvironmentKind platform, string? releaseTag, bool hasLesson)
{
    internal const string WslName = "Ubuntu-24.04";
    internal const string VmName = "operator-complex";
    internal const string Apt = "/usr/bin/apt-get";
    internal const string Policy = "/usr/bin/pkexec";
    internal const string LinuxLauncher = "/opt/operator-complex/launcher/OperatorComplex.Launcher";
    internal static readonly string Wsl = Path.Combine(Environment.SystemDirectory, "wsl.exe");
    private static readonly string[] Packages = ["ros-jazzy-ros-base", "ros-jazzy-ros-gz"];
    private static readonly string[] Install = ["--no-remove", "--no-upgrade", "--assume-yes", "install", .. Packages];
    private static readonly string[] Probe = ["--noprofile", "--norc", "-c", EnvironmentProbe.Linux.ReplaceLineEndings("\n")];
    private const string WindowsHelp = "Нужны WSL 2, Ubuntu-24.04 и WSLg. Включите виртуализацию и установите Ubuntu-24.04 по инструкции Microsoft. Затем завершите первый вход в Ubuntu и повторите проверку. Desktop доступен в Windows.";
    private const string MacHelp = "Для проверки Linux нужна локальная виртуальная машина Lima с именем operator-complex и Ubuntu 24.04. Подготовьте её по инструкции Lima и запустите в своей учётной записи. Пакет Linux x64 не подходит для Ubuntu ARM64. Desktop работает в macOS.";

    internal static RuntimePreparation Current()
    {
        var kind = OperatingSystem.IsWindows() ? EnvironmentKind.Windows
            : OperatingSystem.IsMacOS() ? EnvironmentKind.Mac
            : OperatingSystem.IsLinux() ? EnvironmentKind.Ubuntu : EnvironmentKind.Other;
        var folder = AppContext.BaseDirectory;
        string? tag = null;
        try
        {
            var info = Path.Combine(folder, "RELEASE_INFO.json");
            if (File.Exists(info) && new FileInfo(info).Length < 65536)
            {
                using var metadata = JsonDocument.Parse(File.ReadAllBytes(info));
                if (metadata.RootElement.TryGetProperty("tag", out var value)) tag = value.GetString();
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException or InvalidOperationException) { }
        var desktop = DesktopBundle.Find(folder);
        var directory = desktop == null ? null : Path.GetDirectoryName(desktop);
        return new RuntimePreparation(new SystemTools(), kind, tag,
            directory != null && File.Exists(Path.Combine(directory, RuntimeBundle.Lesson)) &&
            File.Exists(Path.Combine(directory, RuntimeBundle.Models)));
    }

    internal async Task<EnvironmentReport> InspectAsync(CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        ToolResult result;
        switch (platform)
        {
            case EnvironmentKind.Ubuntu:
                result = await tools.RunAsync("/bin/bash", Probe, token);
                break;
            case EnvironmentKind.Windows:
                if (!tools.Exists(Wsl)) return new("WSL не найден", WindowsHelp);
                var installed = await tools.RunAsync(Wsl, ["--list", "--quiet"], token);
                if (!installed.Ok) return WslListFailure(installed);
                if (!ListsUbuntu(installed.Text))
                    return new("Не найдена Ubuntu-24.04", WindowsHelp);
                var running = await tools.RunAsync(Wsl, ["--list", "--running", "--quiet"], token);
                if (!running.Ok) return WslListFailure(running);
                if (!ListsUbuntu(running.Text))
                    return new("Ubuntu-24.04 остановлена", "Можно запустить существующий дистрибутив и проверить его компоненты. Установка и перезапуск других дистрибутивов не выполняются.",
                        Action: PreparationAction.StartWsl);
                result = await tools.RunAsync(Wsl, ["--distribution", WslName, "--exec", "/bin/bash", .. Probe], token);
                break;
            case EnvironmentKind.Mac:
                var lima = new[] { "/opt/homebrew/bin/limactl", "/usr/local/bin/limactl" }.FirstOrDefault(tools.Exists);
                if (lima == null) return new("Lima не найдена", MacHelp);
                var vm = await tools.RunAsync(lima, ["list", "--format", "{{.Status}}", VmName], token);
                if (!vm.Ok || !vm.Text.Trim().Equals("Running", StringComparison.OrdinalIgnoreCase))
                    return new("Машина operator-complex не запущена", MacHelp);
                result = await tools.RunAsync(lima, ["shell", "--start=false", "--workdir", "/", VmName, "/bin/bash", .. Probe], token);
                break;
            default:
                return new("Платформа не поддерживается", "Выберите Desktop. Для Simulation подготовьте Ubuntu 24.04 x64.");
        }

        if (!result.Ok) return new(result.ExitCode == -2 ? "Превышено время проверки" : "Среда недоступна",
            "Не удалось опросить Linux. Закройте незавершённые диалоги первого входа и повторите проверку. Можно продолжить в Desktop.");
        var fields = EnvironmentProbe.Fields(result.Text);
        string Field(string name) => fields.GetValueOrDefault(name, "");
        bool Has(string name) => Field(name) == "1";
        if (Field("os") != "ubuntu" || Field("version") != "24.04")
            return new("Нужна Ubuntu 24.04", "Версия Linux не подтверждена. Пакеты не изменены. Выберите Desktop или проверьте дистрибутив Ubuntu.");
        var amd64 = Field("arch") == "x86_64";
        var simulation = Version.TryParse(Field("sim"), out var sim) && sim.Major == 8;
        var sdf = Version.TryParse(Field("sdf"), out var format) && format.Major == 14;
        var python = Version.TryParse(Field("python"), out var pythonVersion) && pythonVersion.Major == 3;
        var gl = fields.GetValueOrDefault("gl", Field("glx"));
        var hasGl = Version.TryParse(gl, out var glVersion);
        // Compare the API version only. The driver suffix in 3.3.0 is not a newer API.
        var supportedGl = hasGl && (glVersion!.Major > 3 || (glVersion.Major == 3 && glVersion.Minor > 3));
        var components = Has("ros") && simulation && sdf && Has("transport");
        var report = new StringBuilder();
        void Line(bool ok, string description) => report.AppendLine((ok ? "✓  " : "•  ") + description);
        Line(amd64, "Ubuntu 24.04 · " + Field("arch"));
        Line(python && Has("guard"), "Системный Python " + Field("python") + " и setpriv");
        Line(Has("ros"), "ROS 2 Jazzy" + (Has("ros") ? "" : " · среда не загрузилась"));
        Line(simulation && sdf, $"Gazebo Harmonic {Field("sim")} · SDFormat {Field("sdf")}" +
            (simulation && sdf ? "" : " · нужны Sim 8 и SDFormat 14"));
        Line(Has("transport"), "Gazebo Transport 13 и сообщения 10" + (Has("transport") ? "" : " · проверьте модули Python"));
        Line(Has("bridge"), "Дополнительный транспорт ROS 2" + (Has("bridge") ? " · мост и Fast DDS" : " · мост не подтверждён"));
        Line(Has("display"), Has("display") ? "Графический сеанс" : "Войдите в графический сеанс Ubuntu");
        Line(supportedGl, "OpenGL " + (hasGl ? gl : "не подтверждён") +
            (Has("software") ? " · программная отрисовка" : "") + " · для Ogre 2 нужна версия выше 3.3");
        EnvironmentReport Issue(string heading, string help) => new(heading, report + "\n" + help);
        if (platform == EnvironmentKind.Mac)
            return Issue("Диагностика локальной машины Lima", MacHelp +
                "\nПроверка гостевой среды не означает готовность 3D-окна в macOS. Запуск Simulation из macOS пока недоступен.");
        if (!amd64) return Issue("Нужен дистрибутив x64", "Для имеющегося пакета выберите Ubuntu 24.04 x64.");
        if (platform == EnvironmentKind.Windows)
        {
            Line(Has("wsl2"), "Ядро WSL 2");
            Line(Has("wslg"), "WSLg");
            if (!Has("wsl2") || !Has("wslg") || !Has("display"))
                return Issue("Проверьте графику WSL", WindowsHelp);
            if (!Has("guest_launcher") || string.IsNullOrEmpty(releaseTag) || Field("tag") != releaseTag)
                return Issue("Не найден парный комплект Linux", "Установите Linux x64 DEB того же выпуска в Ubuntu-24.04. Не смешивайте версии. Windows Desktop продолжит работать отдельно.");
            return new("Linux Launcher обнаружен в WSLg", report +
                "\nОткроется отдельное окно Linux с выбранным Simulation. Там проверьте зависимости и подтвердите запуск. Записи останутся в домашней папке Ubuntu. Это экспериментальный режим.",
                Action: PreparationAction.OpenWsl, ApprovalKey: releaseTag);
        }
        if (!hasLesson) return Issue("В комплекте нет занятия", "Установите Desktop и Launcher для Linux из одного выпуска. Изменять системные пакеты пока не требуется.");
        if (!python || !Has("guard"))
            return Issue("Проверьте системные утилиты", "Восстановите штатные пакеты python3 и util-linux с помощью администратора Ubuntu.");
        if (!components)
        {
            if (!Has("polkit") || !tools.Exists(Apt))
                return Issue("Потребуется помощь администратора", "Системный установщик или polkit недоступен. Проверьте ROS 2 Jazzy и ros-jazzy-ros-gz по официальной инструкции.");
            var plan = await ResolvePlanAsync(token);
            if (plan == null)
                return Issue("Требуется настройка пакетов", "APT не подтвердил установку без удаления и обновления пакетов. Проверьте источник ROS 2 Jazzy и состояние пакетов ros-jazzy-ros-base и ros-jazzy-ros-gz. Мастер не добавляет репозитории и не меняет ключи.");
            return new("Подготовить Simulation", report + "\n" + plan.Description, Action: PreparationAction.Install, ApprovalKey: plan.Key);
        }
        if (!Has("display")) return Issue("Дисплей недоступен", "Откройте приложение из графического сеанса Ubuntu или выберите Desktop.");
        var confirm = !supportedGl;
        return new(confirm ? "Нужно проверить графику" : "Основные компоненты найдены", report +
            (confirm ? "\nПроверьте драйвер и glxinfo -B. Можно попробовать запуск. Реальная готовность определяется по первому кадру." :
                "\nГотовность занятия подтвердит первый кадр датчиков. Для Desktop внешние службы не требуются."), true, ConfirmGraphics: confirm);
    }

    private static EnvironmentReport WslListFailure(ToolResult result) => new(
        result.ExitCode == -2 ? "Превышено время проверки WSL" : "Не удалось проверить WSL",
        "Проверьте состояние WSL в Windows и повторите проверку. Можно продолжить в Desktop.");

    private static bool ListsUbuntu(string output) => output.Replace("\0", "").Split('\n', StringSplitOptions.TrimEntries)
        .Any(name => name.Equals(WslName, StringComparison.OrdinalIgnoreCase));

    internal sealed record InstallPlan(string Key, string Description);

    internal async Task<InstallPlan?> ResolvePlanAsync(CancellationToken token)
    {
        if (platform != EnvironmentKind.Ubuntu || !hasLesson) return null;
        var preview = await tools.RunAsync(Apt, ["--simulate", .. Install], token);
        var summary = Regex.Match(preview.Text,
            @"(?m)^0 upgraded, ([1-9][0-9]*) newly installed, 0 to remove and [0-9]+ not upgraded\.");
        if (!preview.Ok || !summary.Success || !int.TryParse(summary.Groups[1].Value, out var count) ||
            Regex.IsMatch(preview.Text, @"(?m)^(Remv |Purg |E:|WARNING:)")) return null;
        var actions = preview.Text.Split('\n').Where(line => line.StartsWith("Inst ", StringComparison.Ordinal)).ToArray();
        if (actions.Length != count || actions.Any(line => !Regex.IsMatch(line, @"^Inst [a-z0-9][a-z0-9+.:-]* \(")) ||
            !actions.Any(line => Packages.Any(name => line.StartsWith("Inst " + name + " ", StringComparison.Ordinal))))
            return null;
        var key = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(string.Join("\n", actions))));
        return new(key, $"Будут установлены недостающие пакеты ros-jazzy-ros-base и ros-jazzy-ros-gz с зависимостями. Всего новых пакетов — {actions.Length}. Нужны сеть, место на диске и системное подтверждение прав. Удаление и обновление имеющихся пакетов не запланированы.\n\n" +
            string.Join(", ", actions.Select(row => row.Split(' ')[1])));
    }

    internal async Task<string> ApplyAsync(EnvironmentReport approved, bool consent, CancellationToken token)
    {
        if (!consent || approved.Action == PreparationAction.None) return "Изменения не подтверждены.";
        var current = await InspectAsync(token);
        if (current.Action != approved.Action || current.ApprovalKey != approved.ApprovalKey)
            return "План изменился. Проверьте его заново и подтвердите актуальное действие.";
        token.ThrowIfCancellationRequested();
        if (platform == EnvironmentKind.Ubuntu && current.Action == PreparationAction.Install)
        {
            var run = await tools.RunAsync(Policy, ["--disable-internal-agent", Apt, .. Install],
                CancellationToken.None, packageTransaction: true);
            return run.ExitCode switch
            {
                0 => "APT завершил установку. Сверяем компоненты.",
                126 => "Вы отменили запрос системных прав. Можно вернуться в Desktop.",
                127 => "Система не подтвердила права. Проверьте агент polkit или обратитесь к администратору.",
                _ => "Установка не завершена. Проверьте сеть, место на диске и состояние APT. Дождитесь окончания других установок и повторите проверку."
            };
        }
        if (platform == EnvironmentKind.Windows && current.Action == PreparationAction.StartWsl)
        {
            var start = await tools.RunAsync(Wsl, ["--distribution", WslName, "--exec", "/usr/bin/true"], token);
            return start.Ok ? "Запрос запуска Ubuntu передан. Проверяем дистрибутив." : "Не удалось запустить WSL. Завершите настройку Ubuntu и проверьте виртуализацию.";
        }
        if (platform == EnvironmentKind.Windows && current.Action == PreparationAction.OpenWsl)
        {
            var open = await tools.RunAsync(Wsl, ["--distribution", WslName, "--exec", LinuxLauncher, "--choose-simulation"],
                token, handoff: true);
            return open.Ok ? "Команда передана в WSLg. Проверьте окно Linux Launcher." : "Не удалось открыть Linux Launcher. Проверьте версию пакета и WSLg.";
        }
        return "Неизвестный вариант подготовки. Изменения не применены.";
    }
}
