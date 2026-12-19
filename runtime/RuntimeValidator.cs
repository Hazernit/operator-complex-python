using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Json.Schema;

namespace OperatorComplex.Runtime;

sealed class ContractException(string code, string detail) : Exception(detail)
{
    public string Code { get; } = code;
}

sealed class RuntimeValidator
{
    private static readonly string[] IdentityFields = ["installation_id", "launch_id", "generation"];
    private static readonly HashSet<string> DeviceNames = [
        "CON", "PRN", "AUX", "NUL",
        .. Enumerable.Range(1, 9).SelectMany(number => new[] { $"COM{number}", $"LPT{number}" })
    ];
    private readonly Dictionary<string, JsonSchema> schemas = [];

    public RuntimeValidator(string? directory = null)
    {
        const string prefix = "RuntimeSchemas.";
        var assembly = typeof(RuntimeValidator).Assembly;
        var options = new BuildOptions { Dialect = Dialect.Draft202012, SchemaRegistry = new() };
        var names = directory is null
            ? assembly.GetManifestResourceNames().Where(name => name.StartsWith(prefix, StringComparison.Ordinal))
                .Select(name => name[prefix.Length..])
            : Directory.GetFiles(directory, "*.schema.json").Select(Path.GetFileName);
        // Register definitions before the schemas that refer to them.
        foreach (var name in names.OrderBy(name => name != "common.schema.json"))
        {
            using var stream = directory is null
                ? assembly.GetManifestResourceStream(prefix + name)!
                : File.OpenRead(Path.Combine(directory, name!));
            using var json = JsonDocument.Parse(stream);
            schemas.Add(name![..^".schema.json".Length], JsonSchema.Build(json.RootElement.Clone(), options));
        }
    }

    internal static JsonNode? Parse(string json) =>
        JsonNode.Parse(json, documentOptions: new JsonDocumentOptions { AllowDuplicateProperties = false });

    private static void Require(bool condition, string code, string detail)
    {
        if (!condition)
            throw new ContractException(code, detail);
    }

    public void ValidateDocument(string name, JsonNode? document)
    {
        var version = (document as JsonObject)?["schema_version"]?.ToJsonString() ?? "";
        Require(Regex.IsMatch(version, @"\A-?[0-9]+\z"), "invalid_document", $"{name}: expected integer schema_version");
        Require(version == "1", "unsupported_version", $"{name}: unsupported schema_version");
        Require(schemas[name].Evaluate(JsonSerializer.SerializeToElement(document)).IsValid, "invalid_document", $"{name}: schema rejected the document");
    }

    private static string Text(JsonNode node, string key) => node[key]!.GetValue<string>();

    private static HashSet<string> Ids(JsonNode node, string field) =>
        node[field]!.AsArray().Select(value => value!.GetValue<string>()).ToHashSet(StringComparer.Ordinal);

    private static HashSet<string> Keys(JsonObject node) =>
        node.Select(property => property.Key).ToHashSet(StringComparer.Ordinal);

    private static bool SameUuid(JsonNode left, JsonNode right, string field) =>
        Guid.ParseExact(Text(left, field), "D") == Guid.ParseExact(Text(right, field), "D");

    private static string[] DependencyOrder(JsonObject components)
    {
        var remaining = components.ToDictionary(entry => entry.Key, entry => entry.Value!["depends_on"]!.AsArray().Count);
        var dependents = components.ToDictionary(entry => entry.Key, _ => new List<string>());
        foreach (var (name, entry) in components)
        {
            foreach (var dependency in entry!["depends_on"]!.AsArray().Select(value => value!.GetValue<string>()))
            {
                Require(dependents.ContainsKey(dependency), "unknown_dependency", $"{name} needs {dependency}");
                dependents[dependency].Add(name);
            }
        }

        var ready = new Queue<string>(remaining.Where(entry => entry.Value == 0).Select(entry => entry.Key));
        var order = new List<string>();
        while (ready.TryDequeue(out var name))
        {
            order.Add(name);
            foreach (var dependent in dependents[name])
                if (--remaining[dependent] == 0)
                    ready.Enqueue(dependent);
        }
        Require(order.Count == components.Count, "dependency_cycle", "Distribution dependencies contain a cycle");
        return [.. order];
    }

    private static IEnumerable<string> AssetPaths(JsonNode component) =>
        new[] { Text(component["entrypoint"]!, "path") }
            .Concat(component["resources"]!.AsArray().Select(asset => Text(asset!, "path")));

    private sealed record Profile(HashSet<string> Required, HashSet<string> Optional);

    private static Dictionary<string, Profile> ProfileComponents(JsonNode distribution)
    {
        var available = Keys(distribution["components"]!.AsObject());
        var profiles = new Dictionary<string, Profile>();
        foreach (var name in new[] { "desktop", "simulation" })
        {
            if (distribution["profiles"]![name] is not JsonObject profile)
                continue;
            var required = Ids(profile, "required_components");
            var optional = Ids(profile, "optional_components");
            var allowed = required.Concat(optional).ToHashSet(StringComparer.Ordinal);
            Require(required.IsSubsetOf(available), "missing_required_component", $"{name}: required component absent");
            Require(optional.IsSubsetOf(available) && !required.Overlaps(optional),
                "invalid_profile", $"{name}: invalid optional components");
            Require(required.Contains("desktop"), "missing_required_component", $"{name}: desktop is required");
            if (name == "desktop")
                Require(!allowed.Contains("simulation"), "invalid_profile", "Desktop must be usable without Simulation");
            else
            {
                Require(required.Contains("simulation") && profiles["desktop"].Required.IsSubsetOf(required),
                    "missing_required_component", "Simulation requires the Desktop base and the simulation component");
                Require(profiles["desktop"].Optional.IsSubsetOf(allowed),
                    "invalid_profile", "Simulation must support Desktop options");
            }

            foreach (var component in allowed)
            {
                var dependencies = Ids(distribution["components"]![component]!, "depends_on");
                Require(dependencies.IsSubsetOf(required.Contains(component) ? required : allowed),
                    "invalid_profile", $"{name}: dependency outside {component}'s profile scope");
            }
            profiles.Add(name, new Profile(required, optional));
        }
        return profiles;
    }

    public string[] ValidatePlan(JsonNode distribution, JsonNode installation, JsonNode configuration)
    {
        ValidateDocument("distribution", distribution);
        ValidateDocument("installation", installation);
        ValidateDocument("configuration", configuration);
        Require(SameUuid(installation, configuration, "installation_id"),
            "foreign_installation", "Configuration belongs to another installation");
        Require(Text(distribution, "release_id") == Text(installation, "release_id")
                && Text(distribution, "target") == Text(installation, "target"),
            "installation_mismatch", "Distribution does not match the installed release and target");

        var components = distribution["components"]!.AsObject();
        var order = DependencyOrder(components);
        var profiles = ProfileComponents(distribution);
        var installedProfile = Text(installation, "profile");
        var profile = Text(configuration, "profile");
        Require(profiles.ContainsKey(installedProfile), "profile_unavailable", "Installed profile is absent from the distribution");
        Require(profile == "desktop" || installedProfile == profile,
            "profile_unavailable", "Requested profile is not installed");

        var installed = installation["components"]!.AsObject();
        var installedIds = Keys(installed);
        var installedScope = profiles[installedProfile];
        Require(installedScope.Required.IsSubsetOf(installedIds),
            "missing_required_component", "Installation lacks required components");
        foreach (var (name, version) in installed)
        {
            Require(installedScope.Required.Contains(name) || installedScope.Optional.Contains(name),
                "installation_mismatch", $"{name}: component outside installed profile");
            var component = components[name]!;
            Require(Text(component, "version") == version!.GetValue<string>(),
                "installation_mismatch", $"{name}: component version differs");
            Require(Ids(component, "depends_on").IsSubsetOf(installedIds),
                "missing_dependency", $"{name}: dependency is not installed");
            foreach (var path in AssetPaths(component))
                Require(!path.Split('/').Any(part => DeviceNames.Contains(part.Split('.')[0].TrimEnd().ToUpperInvariant())),
                    "path_escape", $"{name}: reserved device in asset path");
        }

        var enabled = Ids(configuration, "enabled_optional_components");
        var requested = profiles[profile];
        Require(enabled.IsSubsetOf(requested.Optional) && enabled.IsSubsetOf(installedIds),
            "component_unavailable", "An enabled option is not available in the requested profile");
        var selected = requested.Required.Concat(enabled).ToHashSet(StringComparer.Ordinal);
        foreach (var name in selected)
            Require(Ids(components[name]!, "depends_on").IsSubsetOf(selected),
                "missing_dependency", $"{name}: enable its dependencies");
        return [.. order.Where(selected.Contains)];
    }

    public static void CheckAssetPaths(JsonNode distribution, IEnumerable<string> selected, string root)
    {
        foreach (var name in selected)
            CheckComponentPaths(distribution["components"]![name]!, root);
    }

    internal static void CheckComponentPaths(JsonNode component, string root)
    {
        foreach (var relative in AssetPaths(component))
        {
            var path = root;
            var attributes = default(FileAttributes);
            try
            {
                foreach (var part in relative.Split('/'))
                {
                    path = Path.Combine(path, part);
                    attributes = File.GetAttributes(path);
                    Require(!attributes.HasFlag(FileAttributes.ReparsePoint), "path_escape", relative);
                }
                Require(!attributes.HasFlag(FileAttributes.Directory), "asset_unavailable", relative);
            }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException)
            {
                throw new ContractException("asset_unavailable", relative);
            }
        }
    }

    public void ValidateSession(JsonNode distribution, JsonNode installation, JsonNode configuration, JsonNode session)
    {
        var selected = ValidatePlan(distribution, installation, configuration);
        ValidateDocument("session", session);
        Require(SameUuid(session, installation, "installation_id"), "foreign_installation", "Session belongs to another installation");
        Require(Text(session, "profile") == Text(configuration, "profile")
                && Text(session, "release_id") == Text(installation, "release_id"),
            "session_mismatch", "Session does not describe the validated plan");

        var components = session["components"]!.AsObject();
        Require(Keys(components).SetEquals(selected), "session_mismatch", "Session components differ from the plan");
        bool Usable(string name) =>
            Text(components[name]!, "state") == "ready" && Text(components[name]!, "health") != "unhealthy";

        if (Text(session, "phase") == "starting")
        {
            foreach (var (name, component) in components)
                if (Text(component!, "state") is "starting" or "ready")
                    Require(Ids(distribution["components"]![name]!, "depends_on").All(Usable),
                        "premature_ready", $"{name}: dependencies must be ready before startup");
        }
        if (Text(session, "phase") == "ready")
        {
            var profile = distribution["profiles"]![Text(session, "profile")]!;
            Require(Ids(profile, "required_components").All(Usable),
                "premature_ready", "All required components must be ready and usable");
        }
    }

    public void ValidateEvent(JsonNode message, JsonNode session, long lastSequence = 0, bool optional = false)
    {
        ValidateDocument("event", message);
        Require(SameUuid(message, session, "installation_id"), "foreign_installation", "Event is for another installation");
        Require(SameUuid(message, session, "launch_id"), "foreign_launch", "Event is for another attempt");
        Require(Number(message, "generation") == Number(session, "generation"),
            "generation_mismatch", "Event generation differs from the active attempt");
        var component = session["components"]![Text(message, "component")];
        Require(component is not null, "foreign_component", "Component is outside the plan");
        Require(Number(message, "sequence") > lastSequence, "stale_event", "Event has already been superseded");
        var kind = Text(message, "event");
        var phase = Text(session, "phase");
        if (kind == "ready")
            Require((phase == "starting" || (optional && phase == "ready")) && Text(component!, "state") == "starting",
                "unexpected_ready", "Component is no longer waiting for readiness");
        else if (kind is "stop_requested" or "stopped")
            Require(phase is "stopping" or "recovering", "unexpected_event", "There is no active stop");
        else
            Require(phase is not ("stopped" or "failed"), "unexpected_event", "The attempt has ended");
    }

    private static decimal Number(JsonNode document, string key) => document[key]!.GetValue<decimal>();

    public JsonObject AdaptLegacyReady(JsonNode legacy, JsonNode binding, JsonNode session, long lastSequence = 0)
    {
        ValidateDocument("legacy-ready", legacy);
        Require(SameUuid(legacy, binding, "launch_id"), "foreign_launch", "Legacy ready.json is for another attempt");
        var message = new JsonObject
        {
            ["schema_version"] = 1, ["event"] = "ready", ["component"] = "desktop", ["sequence"] = 1m,
        };
        foreach (var key in IdentityFields)
            message[key] = binding[key]!.DeepClone();
        ValidateEvent(message, session, lastSequence);
        return message;
    }
}
