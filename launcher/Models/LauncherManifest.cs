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

    [JsonPropertyName("leadership")]
    public TeamGroup Leadership { get; set; } = new();

    [JsonPropertyName("groups")]
    public List<TeamGroup> Groups { get; set; } = new();

    [JsonPropertyName("additionalParticipants")]
    public TeamGroup? AdditionalParticipants { get; set; }
}

public class TeamGroup
{
    [JsonPropertyName("title")]
    public string Title { get; set; } = string.Empty;

    [JsonPropertyName("summary")]
    public string? Summary { get; set; }

    [JsonPropertyName("note")]
    public string? Note { get; set; }

    [JsonPropertyName("members")]
    public List<TeamMember> Members { get; set; } = new();

    [JsonIgnore]
    public bool HasSummary => !string.IsNullOrWhiteSpace(Summary);

    [JsonIgnore]
    public bool HasNote => !string.IsNullOrWhiteSpace(Note);

    [JsonIgnore]
    public bool HasMembers => Members.Count > 0;
}

public class TeamMember
{
    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;

    [JsonPropertyName("namePending")]
    public bool NamePending { get; set; }
}
