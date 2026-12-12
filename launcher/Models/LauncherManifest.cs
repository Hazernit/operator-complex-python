using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace OperatorComplex.Launcher.Models;

public class LauncherManifest
{
    [JsonPropertyName("appName")]
    public string AppName { get; set; } = string.Empty;

    [JsonPropertyName("subtitle")]
    public string Subtitle { get; set; } = string.Empty;

    [JsonPropertyName("organization")]
    public string Organization { get; set; } = string.Empty;

    [JsonPropertyName("version")]
    public string Version { get; set; } = string.Empty;

    [JsonPropertyName("isDemoTeam")]
    public bool IsDemoTeam { get; set; }

    [JsonPropertyName("team")]
    public List<TeamMember> Team { get; set; } = new();
}

public class TeamMember
{
    [JsonPropertyName("fullName")]
    public string FullName { get; set; } = string.Empty;

    [JsonPropertyName("role")]
    public string Role { get; set; } = string.Empty;
}
