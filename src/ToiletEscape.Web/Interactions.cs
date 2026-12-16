using System.Text.Json;
using System.Text.Json.Serialization;

namespace ToiletEscape.Web;

/// <summary>Navigation options of one viewpoint.</summary>
public sealed record ViewRule(
    [property: JsonPropertyName("turn")] bool Turn = false,
    [property: JsonPropertyName("look_moves")] bool LookMoves = true,
    [property: JsonPropertyName("back")] string? Back = null,
    [property: JsonPropertyName("back_label")] string? BackLabel = null);

/// <summary>An inventory item.</summary>
public sealed record ItemInfo(
    [property: JsonPropertyName("name")] string Name,
    [property: JsonPropertyName("icon")] string? Icon = null,
    [property: JsonPropertyName("text")] string? Text = null);

/// <summary>How an object state looks in the scene (node names as in Blender).</summary>
public sealed record VisualSpec(
    [property: JsonPropertyName("hide")] string[]? Hide = null,
    [property: JsonPropertyName("show")] string[]? Show = null,
    [property: JsonPropertyName("open")] string[]? Open = null,
    [property: JsonPropertyName("close")] string[]? Close = null,
    [property: JsonPropertyName("play")] string[]? Play = null,
    [property: JsonPropertyName("watch")] double[]? Watch = null,
    [property: JsonPropertyName("watch_stay")] bool? WatchStay = null,
    [property: JsonPropertyName("watch_seconds")] double? WatchSeconds = null,
    [property: JsonPropertyName("yank")] string[]? Yank = null,
    [property: JsonPropertyName("tug")] string[]? Tug = null,
    [property: JsonPropertyName("tug_scale")] double? TugScale = null,
    [property: JsonPropertyName("plunge")] string[]? Plunge = null,
    [property: JsonPropertyName("carry")] string[]? Carry = null,
    [property: JsonPropertyName("lamp")] double[]? Lamp = null,
    [property: JsonPropertyName("corridor")] double? Corridor = null,
    [property: JsonPropertyName("tint")] Dictionary<string, double[]>? Tint = null,
    [property: JsonPropertyName("stagger")] double? Stagger = null,
    [property: JsonPropertyName("delay")] double? Delay = null,
    [property: JsonPropertyName("press")] string[]? Press = null,
    [property: JsonPropertyName("pressed")] string[]? Pressed = null,
    [property: JsonPropertyName("released")] string[]? Released = null,
    [property: JsonPropertyName("flush")] string? Flush = null,
    [property: JsonPropertyName("flash")] string[]? Flash = null,
    [property: JsonPropertyName("flash_move")] double[]? FlashMove = null,
    [property: JsonPropertyName("flash_seconds")] double? FlashSeconds = null,
    [property: JsonPropertyName("flash_turn")] double? FlashTurn = null,
    [property: JsonPropertyName("flash_turn_from")] double? FlashTurnFrom = null,
    [property: JsonPropertyName("flash_axis")] double[]? FlashAxis = null,
    [property: JsonPropertyName("rattle")] string[]? Rattle = null,
    [property: JsonPropertyName("rattle_move")] double[]? RattleMove = null,
    [property: JsonPropertyName("rattle_delay")] double? RattleDelay = null,
    [property: JsonPropertyName("handle")] string[]? Handle = null,
    [property: JsonPropertyName("handle_pivot")] string? HandlePivot = null,
    [property: JsonPropertyName("handle_axis")] double[]? HandleAxis = null,
    [property: JsonPropertyName("handle_deg")] double? HandleDeg = null,
    [property: JsonPropertyName("handle_tries")] int? HandleTries = null,
    [property: JsonPropertyName("sfx")] string[]? Sfx = null,
    [property: JsonPropertyName("ambient")] Dictionary<string, double>? Ambient = null,
    [property: JsonPropertyName("wet")] string? Wet = null,
    [property: JsonPropertyName("fire")] Dictionary<string, double[]>? Fire = null,
    [property: JsonPropertyName("power")] double? Power = null,
    [property: JsonPropertyName("sparks")] double[]? Sparks = null,
    [property: JsonPropertyName("sway")] Dictionary<string, double[]>? Sway = null);

/// <summary>One beat of the game intro (after the start click): wait, then sounds, visual and a line.</summary>
public sealed record IntroBeat(
    [property: JsonPropertyName("delay")] double Delay = 0,
    [property: JsonPropertyName("text")] string? Text = null,
    [property: JsonPropertyName("sfx")] string[]? Sfx = null,
    [property: JsonPropertyName("visual")] VisualSpec? Visual = null);

/// <summary>One line of the ending's damage report, shown when its state conditions hold.</summary>
public sealed record EndingLine(
    [property: JsonPropertyName("if")] Dictionary<string, string>? If = null,
    [property: JsonPropertyName("text")] string Text = "");

/// <summary>Destruction score on the report screen: one line, {0} = share of the listed damages that the
/// final states show (each 'if' block counts once, all equal).</summary>
public sealed record DamageScore(
    [property: JsonPropertyName("text")] string Text = "",
    [property: JsonPropertyName("items")] EndingLine[]? Items = null);

/// <summary>End of the game in two screens: outcome (title, text), then the damage report built from the
/// final states (report title, lines, footer) with the restart button.</summary>
public sealed record Ending(
    [property: JsonPropertyName("title")] string Title = "",
    [property: JsonPropertyName("text")] string Text = "",
    [property: JsonPropertyName("report_title")] string ReportTitle = "",
    [property: JsonPropertyName("report")] EndingLine[]? Report = null,
    [property: JsonPropertyName("footer")] string Footer = "",
    [property: JsonPropertyName("next")] string Next = "Weiter",
    [property: JsonPropertyName("restart")] string Restart = "Nochmal");

/// <summary>One entry of an object's action menu: conditions, effects, response.</summary>
public sealed record ObjectAction(
    [property: JsonPropertyName("label")] string Label,
    [property: JsonPropertyName("do")] string Do = "say",
    [property: JsonPropertyName("target")] string? Target = null,
    [property: JsonPropertyName("text")] string? Text = null,
    [property: JsonPropertyName("only_at")] string[]? OnlyAt = null,
    [property: JsonPropertyName("not_at")] string[]? NotAt = null,
    [property: JsonPropertyName("if")] Dictionary<string, string>? If = null,
    [property: JsonPropertyName("has")] string? Has = null,
    [property: JsonPropertyName("lacks")] string? Lacks = null,
    [property: JsonPropertyName("set")] Dictionary<string, string>? Set = null,
    [property: JsonPropertyName("give")] string[]? Give = null,
    [property: JsonPropertyName("take")] string[]? Take = null,
    [property: JsonPropertyName("visual")] VisualSpec? Visual = null,
    [property: JsonPropertyName("when")] Dictionary<string, string>? When = null,
    [property: JsonPropertyName("sfx")] string[]? Sfx = null,
    // later effects, tied to a line of the text: run when the dialog page with that line comes up
    // (the player clicks on), so the story happens in the order it is told. A page starts at each such line.
    [property: JsonPropertyName("steps")] ObjectAction[]? Steps = null,
    [property: JsonPropertyName("at_line")] int AtLine = 0,
    // timers only: seconds the 'if' conditions must hold before the entry fires
    [property: JsonPropertyName("after")] double After = 0)
{
    public bool OfferedAt(string viewpoint, GameState state) =>
        (OnlyAt is null || OnlyAt.Contains(viewpoint)) &&
        (NotAt is null || !NotAt.Contains(viewpoint)) &&
        (If is null || If.All(c => state.Matches(c.Key, c.Value))) &&
        (Has is null || state.Has(Has)) &&
        (Lacks is null || !state.Has(Lacks));
}

/// <summary>Object states and inventory of one play session.</summary>
public sealed class GameState(IReadOnlyDictionary<string, string> initial)
{
    private readonly Dictionary<string, string> states = new(initial);
    private readonly List<string> inventory = [];

    public IReadOnlyList<string> Inventory => inventory;

    public string? Get(string id) => states.GetValueOrDefault(id);

    public bool Has(string item) => inventory.Contains(item);

    /// <summary>Sets a state from code (e.g. the water level); true if it changed.</summary>
    public bool Set(string id, string value)
    {
        if (Get(id) == value) return false;
        states[id] = value;
        return true;
    }

    /// <summary>"value" = state equals value, "!value" = state differs.</summary>
    /// <summary>"x" equals, "!x" differs, "x|y" one of them.</summary>
    public bool Matches(string id, string condition) =>
        condition.StartsWith('!') ? !condition[1..].Split('|').Contains(Get(id))
                                  : condition.Split('|').Contains(Get(id));

    /// <summary>Every state an action sets, changed or not (e.g. timers restart when fed again).</summary>
    public event Action<IEnumerable<string>>? StatesSet;

    /// <summary>Applies the action's effects; returns the objects whose state changed.</summary>
    public List<string> Apply(ObjectAction action)
    {
        if (action.Set is { Count: > 0 }) StatesSet?.Invoke(action.Set.Keys);
        var changed = new List<string>();
        foreach (var (id, value) in action.Set ?? [])
        {
            if (Get(id) == value) continue;
            states[id] = value;
            changed.Add(id);
        }
        foreach (var item in action.Give ?? []) if (!inventory.Contains(item)) inventory.Add(item);
        foreach (var item in action.Take ?? []) inventory.Remove(item);
        return changed;
    }

    public IEnumerable<KeyValuePair<string, string>> All => states;
}

/// <summary>Navigation, actions, items and state visuals, loaded from wwwroot/data/interactions.de.json.</summary>
public sealed class InteractionBook
{
    [JsonPropertyName("views")] public Dictionary<string, ViewRule> Views { get; init; } = [];
    [JsonPropertyName("inspect_views")] public Dictionary<string, string> InspectViews { get; init; } = [];
    [JsonPropertyName("aliases")] public Dictionary<string, string> Aliases { get; init; } = [];
    [JsonPropertyName("initial_state")] public Dictionary<string, string> InitialState { get; init; } = [];
    [JsonPropertyName("ambient_start")] public Dictionary<string, double> AmbientStart { get; init; } = [];
    [JsonPropertyName("items")] public Dictionary<string, ItemInfo> Items { get; init; } = [];
    [JsonPropertyName("visuals")] public Dictionary<string, Dictionary<string, VisualSpec>> Visuals { get; init; } = [];
    [JsonPropertyName("default_actions")] public ObjectAction[] DefaultActions { get; init; } = [];
    /// <summary>Played once after the start click: the player says something and tries the door.</summary>
    [JsonPropertyName("intro")] public IntroBeat[] Intro { get; init; } = [];
    /// <summary>Lines for an item tried on an object it does nothing for (rotating).</summary>
    [JsonPropertyName("use_fail")] public string[] UseFail { get; init; } = [];
    [JsonPropertyName("ending")] public Ending Ending { get; init; } = new();
    [JsonPropertyName("game_over")] public Ending GameOver { get; init; } = new();
    [JsonPropertyName("damage")] public DamageScore Damage { get; init; } = new();
    /// <summary>Side effects of handling an object at all (any action except looking), e.g. a cracked
    /// sink breaking further. The first entry whose conditions hold is applied after the action.</summary>
    [JsonPropertyName("touch")] public Dictionary<string, ObjectAction[]> Touch { get; init; } = [];
    [JsonPropertyName("actions")] public Dictionary<string, ObjectAction[]> Actions { get; init; } = [];
    /// <summary>Follow-up effects of state changes, whatever caused them: an entry fires when one of its
    /// 'when' states has just changed to the given value and its 'if' conditions hold (e.g. the soap
    /// falls with the sink if it was still lying on it).</summary>
    [JsonPropertyName("reactions")] public ObjectAction[] Reactions { get; init; } = [];
    /// <summary>Things that happen by themselves: an entry fires once its 'if' conditions have held for
    /// 'after' seconds (set, sfx, visual, text). Setting any of its 'if' states again restarts the count.</summary>
    [JsonPropertyName("timers")] public ObjectAction[] Timers { get; init; } = [];

    public static InteractionBook Empty { get; } = new();

    public static InteractionBook Parse(string json) =>
        JsonSerializer.Deserialize<InteractionBook>(json, new JsonSerializerOptions { ReadCommentHandling = JsonCommentHandling.Skip })
        ?? Empty;

    public ViewRule ViewFor(string viewpoint) => Views.GetValueOrDefault(viewpoint) ?? new ViewRule();

    /// <summary>Parts that share another object's menu (bin lid/pedal -> bin).</summary>
    public string Resolve(string interactable) => Aliases.GetValueOrDefault(interactable, interactable);

    /// <summary>Menu entries for the object, filtered by place and game state.</summary>
    public IReadOnlyList<ObjectAction> ActionsFor(string interactable, string viewpoint, GameState state) =>
        Actions.GetValueOrDefault(Resolve(interactable), DefaultActions).Where(a => a.OfferedAt(viewpoint, state)).ToList();

    /// <summary>Viewpoint 'Ansehen' walks to, or null to stay where the player is.</summary>
    public string? InspectViewFor(string interactable, string viewpoint)
    {
        if (!ViewFor(viewpoint).LookMoves) return null;
        var target = InspectViews.GetValueOrDefault(interactable) ?? InspectViews.GetValueOrDefault(Resolve(interactable));
        return target == viewpoint ? null : target;
    }

    public VisualSpec? VisualFor(string id, string? state) =>
        state is not null && Visuals.TryGetValue(id, out var byState) ? byState.GetValueOrDefault(state) : null;

    public ItemInfo ItemFor(string id) => Items.GetValueOrDefault(id) ?? new ItemInfo(id);

    /// <summary>Every node name some visual tints: the viewer prepares their materials at load, because the
    /// first tint clones a material and would compile it mid-game (a visible hitch).</summary>
    public IEnumerable<string> TintTargets()
    {
        IEnumerable<ObjectAction> All(IEnumerable<ObjectAction> actions) =>
            actions.SelectMany(a => All(a.Steps ?? []).Prepend(a));
        var specs = Visuals.Values.SelectMany(v => v.Values)
            .Concat(All(Actions.Values.SelectMany(a => a)).Concat(All(Touch.Values.SelectMany(a => a)))
                    .Concat(All(Timers)).Concat(All(Reactions)).Select(a => a.Visual))
            .Concat(Intro.Select(b => b.Visual));
        return specs.SelectMany(v => v?.Tint?.Keys ?? Enumerable.Empty<string>()).Distinct();
    }
}
