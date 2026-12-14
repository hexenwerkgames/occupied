using System.Text.Json;

namespace ToiletEscape.Web;

/// <summary>
/// Player comments loaded from wwwroot/data/comments.de.json. Keys are the 'interactable'
/// custom properties from Blender. Tracks which comments were already shown.
/// </summary>
public sealed class CommentBook
{
    private readonly Dictionary<string, string[]> click;
    private readonly Dictionary<string, string[]> firstClick;
    private readonly Dictionary<string, string[]> events;
    private readonly string[] fallback;

    private readonly Dictionary<string, int> clickCount = [];
    private readonly HashSet<string> shownOnce = [];

    private CommentBook(Dictionary<string, string[]> click, Dictionary<string, string[]> firstClick,
                        Dictionary<string, string[]> events, string[] fallback)
    {
        this.click = click;
        this.firstClick = firstClick;
        this.events = events;
        this.fallback = fallback;
    }

    public static CommentBook Empty { get; } = new([], [], [], []);

    public static CommentBook Parse(string json)
    {
        using var doc = JsonDocument.Parse(json, new JsonDocumentOptions { CommentHandling = JsonCommentHandling.Skip });
        var root = doc.RootElement;
        return new CommentBook(Section(root, "click"), Section(root, "first_click"), Section(root, "event"),
                               root.TryGetProperty("fallback", out var fb) ? Lines(fb) : []);
    }

    /// <summary>Comment for 'Ansehen': the first_click comment once, if any; then the click
    /// variants, cycling on repeated clicks. A key "interactable@state" (e.g. "trash_bin@open")
    /// takes precedence while the object is in that state.</summary>
    /// <summary>True if there are click comments for exactly this interactable.</summary>
    public bool Has(string interactable) => click.ContainsKey(interactable) || firstClick.ContainsKey(interactable);

    public string? OnClick(string interactable, string? state = null)
    {
        if (Once("first_click:" + interactable, firstClick.GetValueOrDefault(interactable)) is { } first) return first;
        var key = state is not null && click.ContainsKey($"{interactable}@{state}") ? $"{interactable}@{state}" : interactable;
        var lines = click.GetValueOrDefault(key, fallback);
        if (lines.Length == 0) return null;
        var n = clickCount.GetValueOrDefault(key);
        clickCount[key] = n + 1;
        return lines[n % lines.Length];
    }

    /// <summary>Comment the first time an event happens, otherwise null.</summary>
    public string? OnEvent(string name) => Once("event:" + name, events.GetValueOrDefault(name));

    private string? Once(string key, string[]? lines)
    {
        if (lines is not { Length: > 0 } || !shownOnce.Add(key)) return null;
        return lines[0];
    }

    private static Dictionary<string, string[]> Section(JsonElement root, string name)
    {
        var result = new Dictionary<string, string[]>();
        if (root.TryGetProperty(name, out var section) && section.ValueKind == JsonValueKind.Object)
        {
            foreach (var p in section.EnumerateObject()) result[p.Name] = Lines(p.Value);
        }
        return result;
    }

    private static string[] Lines(JsonElement e) => e.ValueKind switch
    {
        JsonValueKind.Array => e.EnumerateArray().Select(x => x.GetString() ?? "").ToArray(),
        JsonValueKind.String => [e.GetString() ?? ""],
        _ => [],
    };
}
