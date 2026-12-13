using System.Text.Json;
using System.Text.Json.Serialization;

namespace ToiletEscape.Web;

/// <summary>Navigation options of one viewpoint.</summary>
public sealed record ViewRule(
    [property: JsonPropertyName("turn")] bool Turn = false,
    [property: JsonPropertyName("look_moves")] bool LookMoves = true,
    [property: JsonPropertyName("back")] string? Back = null,
    [property: JsonPropertyName("back_label")] string? BackLabel = null);

/// <summary>One entry of an object's action menu.</summary>
public sealed record ObjectAction(
    [property: JsonPropertyName("label")] string Label,
    [property: JsonPropertyName("do")] string Do,
    [property: JsonPropertyName("target")] string? Target = null,
    [property: JsonPropertyName("text")] string? Text = null,
    [property: JsonPropertyName("only_at")] string[]? OnlyAt = null,
    [property: JsonPropertyName("not_at")] string[]? NotAt = null)
{
    public bool OfferedAt(string viewpoint) =>
        (OnlyAt is null || OnlyAt.Contains(viewpoint)) && (NotAt is null || !NotAt.Contains(viewpoint));
}

/// <summary>Navigation and action menus, loaded from wwwroot/data/interactions.de.json.</summary>
public sealed class InteractionBook
{
    [JsonPropertyName("views")] public Dictionary<string, ViewRule> Views { get; init; } = [];
    [JsonPropertyName("inspect_views")] public Dictionary<string, string> InspectViews { get; init; } = [];
    [JsonPropertyName("default_actions")] public ObjectAction[] DefaultActions { get; init; } = [];
    [JsonPropertyName("actions")] public Dictionary<string, ObjectAction[]> Actions { get; init; } = [];

    public static InteractionBook Empty { get; } = new();

    public static InteractionBook Parse(string json) =>
        JsonSerializer.Deserialize<InteractionBook>(json, new JsonSerializerOptions { ReadCommentHandling = JsonCommentHandling.Skip })
        ?? Empty;

    public ViewRule ViewFor(string viewpoint) => Views.GetValueOrDefault(viewpoint) ?? new ViewRule();

    /// <summary>Menu entries for the object, filtered by where the player is.</summary>
    public IReadOnlyList<ObjectAction> ActionsFor(string interactable, string viewpoint) =>
        Actions.GetValueOrDefault(interactable, DefaultActions).Where(a => a.OfferedAt(viewpoint)).ToList();

    /// <summary>Viewpoint 'Ansehen' walks to, or null to stay where the player is.</summary>
    public string? InspectViewFor(string interactable, string viewpoint)
    {
        if (!ViewFor(viewpoint).LookMoves) return null;
        var target = InspectViews.GetValueOrDefault(interactable);
        return target == viewpoint ? null : target;
    }
}
