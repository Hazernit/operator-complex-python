using OperatorComplex.Runtime;
using System.Text.Json.Nodes;

var repository = args.Length == 1 ? Path.GetFullPath(args[0]) : Directory.GetCurrentDirectory();
var schemas = Path.Combine(repository, "contracts", "runtime", "v1");
var validator = new RuntimeValidator(schemas);
var cases = Read(Path.Combine(repository, "tests", "runtime", "cases.json")).AsArray();
var failed = false;
foreach (var entry in cases)
{
    var test = entry!.AsObject();
    var name = test["name"]!.GetValue<string>();
    var expected = test["expected"]!.GetValue<string>();
    var actual = "ok";
    try
    {
        Check(test);
    }
    catch (ContractException error)
    {
        actual = error.Code;
    }
    Console.WriteLine($"{name}\t{actual}");
    if (expected != actual)
    {
        Console.Error.WriteLine($"{name}: expected {expected}, got {actual}");
        failed = true;
    }
}
return failed ? 1 : 0;

static JsonNode Read(string path) => JsonNode.Parse(File.ReadAllText(path))!;

void Check(JsonObject test)
{
    var example = test["example"]?.GetValue<string>() ?? "desktop";
    var documents = Read(Path.Combine(schemas, "examples", example + ".json")).AsObject();
    var binding = documents["session"]!.DeepClone();
    if (test["changes"] is JsonObject changes)
    {
        foreach (var (path, replacement) in changes)
        {
            var fields = path.Split('/');
            JsonNode parent = documents;
            foreach (var key in fields[..^1])
                parent = parent[key]!;
            parent[fields[^1]] = replacement?.DeepClone();
        }
    }

    var operation = test["operation"]!.GetValue<string>();
    if (documents.ContainsKey(operation))
    {
        validator.ValidateDocument(operation, documents[operation]);
        return;
    }
    var distribution = documents["distribution"]!;
    var installation = documents["installation"]!;
    var configuration = documents["configuration"]!;
    if (operation is "plan" or "paths")
    {
        var order = validator.ValidatePlan(distribution, installation, configuration);
        if (test["order"] is JsonArray expected && !order.SequenceEqual(expected.Select(value => value!.GetValue<string>())))
            throw new InvalidOperationException($"Unexpected plan: {string.Join(", ", order)}");
        if (operation == "paths")
            CheckPaths(distribution, order, test["path_mode"]!.GetValue<string>());
        return;
    }

    var session = documents["session"]!;
    validator.ValidateSession(distribution, installation, configuration, session);
    var lastSequence = test["last_sequence"]?.GetValue<long>() ?? 0;
    switch (operation)
    {
        case "adapt":
            var message = validator.AdaptLegacyReady(documents["legacy-ready"]!, binding, session, lastSequence);
            if (!JsonNode.DeepEquals(message, documents["event"]))
                throw new InvalidOperationException($"Adapted event differs from the native example: {message}");
            break;
        case "consume":
            validator.ValidateEvent(documents["event"]!, session, lastSequence);
            break;
        case "snapshot":
            break;
        default:
            throw new InvalidOperationException($"Unknown operation: {operation}");
    }
}

static void CheckPaths(JsonNode distribution, string[] selected, string mode)
{
    var temporary = Directory.CreateTempSubdirectory("runtime-v1-");
    try
    {
        var root = temporary.CreateSubdirectory("installation").FullName;
        var target = mode == "symlink" ? temporary.CreateSubdirectory("outside").FullName : root;
        if (mode != "missing")
        {
            foreach (var name in selected)
            {
                var component = distribution["components"]![name]!;
                var assets = new[] { component["entrypoint"] }.AsEnumerable();
                if (mode != "missing-resource")
                    assets = assets.Concat(component["resources"]!.AsArray());
                foreach (var asset in assets)
                {
                    var path = Path.Combine(target, asset!["path"]!.GetValue<string>());
                    Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                    File.WriteAllText(path, "");
                }
            }
        }
        if (mode == "symlink")
        {
            var entrypoint = distribution["components"]![selected[0]]!["entrypoint"]!["path"]!.GetValue<string>();
            var segment = entrypoint.Split('/')[0];
            Directory.CreateSymbolicLink(Path.Combine(root, segment), Path.Combine(target, segment));
        }
        RuntimeValidator.CheckAssetPaths(distribution, selected, root);
    }
    finally
    {
        temporary.Delete(recursive: true);
    }
}
