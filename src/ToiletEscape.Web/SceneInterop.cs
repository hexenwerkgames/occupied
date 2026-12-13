namespace ToiletEscape.Web;

/// <summary>Viewpoint as reported by the Babylon scene (from the VP_* empties in Blender).</summary>
public sealed record ViewpointInfo(string Name, bool Start, string? Pose);

/// <summary>A clicked interactable object with its custom properties from Blender.</summary>
public sealed record PickInfo(string Node, string Interactable, Dictionary<string, string> Props);

/// <summary>Display names. Navigation and actions: wwwroot/data/interactions.de.json.</summary>
public static class RoomRules
{
    public static readonly IReadOnlyDictionary<string, string> ViewpointLabels = new Dictionary<string, string>
    {
        ["VP_Center"] = "Mitte",
        ["VP_Sink"] = "Waschbecken",
        ["VP_CrouchBin"] = "Mülleimer (gebückt)",
        ["VP_CrouchToilet"] = "WC (gebückt)",
        ["VP_DoorGap"] = "Türspalt (liegend)",
        ["VP_ToiletLid"] = "Auf dem Klodeckel",
    };

    public static readonly IReadOnlyDictionary<string, string> ObjectLabels = new Dictionary<string, string>
    {
        ["door"] = "Tür",
        ["door_handle"] = "Türdrücker",
        ["square_spindle"] = "Vierkant (Knauf fehlt)",
        ["toilet"] = "WC",
        ["toilet_seat"] = "Klobrille",
        ["toilet_lid"] = "Klodeckel",
        ["flush_plate"] = "Drückerplatte",
        ["sink"] = "Waschbecken",
        ["faucet"] = "Wasserhahn",
        ["siphon"] = "Siphon",
        ["angle_valve"] = "Eckventil",
        ["soap"] = "Seife",
        ["mirror"] = "Spiegel",
        ["paper_holder"] = "Klopapierhalter",
        ["paper_holder_rod"] = "Halterstange",
        ["toilet_paper"] = "Klopapier",
        ["trash_bin"] = "Mülleimer",
        ["trash_lid"] = "Mülleimerdeckel",
        ["trash_pedal"] = "Tretpedal",
        ["toilet_brush"] = "Klobürste",
        ["plunger"] = "Pümpel",
        ["vent_grille"] = "Lüftungsgitter",
        ["ceiling_lamp"] = "Deckenleuchte",
        ["coin"] = "50-Cent-Münze",
    };

    public static string LabelForViewpoint(string name) => ViewpointLabels.GetValueOrDefault(name, name);

    public static string LabelForObject(string interactable) => ObjectLabels.GetValueOrDefault(interactable, interactable);
}
