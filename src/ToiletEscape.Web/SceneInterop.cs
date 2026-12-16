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
        ["square_spindle"] = "Vierkant (Drehknauf fehlt)",
        ["square_spindle@knob_on"] = "Drehknauf",
        ["door_wedge"] = "Keil unter der Tür",
        ["sink_chunk"] = "Stück vom Waschbecken",
        ["floor_cracks"] = "Gesprungene Fliese",
        ["tile_cracks"] = "Gesprungene Fliese",
        ["soap_wall"] = "Seife (in der Wand)",
        ["brick_wall"] = "Backsteinwand",
        ["plaster_rubble"] = "Putzbrocken",
        ["ceiling_lamp@damaged"] = "Kaputte Deckenleuchte",
        ["door@open"] = "Offene Tür",
        ["toilet"] = "WC",
        ["toilet_seat"] = "Klobrille",
        ["toilet_lid"] = "Klodeckel",
        ["toilet_lid@broken"] = "Zerbrochener Klodeckel",
        ["flush_plate"] = "Drückerplatte",
        ["sink"] = "Waschbecken",
        ["faucet"] = "Wasserhahn",
        ["siphon"] = "Siphon",
        ["angle_valve"] = "Eckventil",
        ["soap"] = "Seife",
        ["mirror"] = "Spiegel",
        ["paper_holder"] = "Klopapierhalter",
        ["paper_holder_rod"] = "Federstange",
        ["toilet_paper"] = "Klopapier",
        ["trash_bin"] = "Mülleimer",
        ["trash_lid"] = "Mülleimerdeckel",
        ["trash_pedal"] = "Tretpedal",
        ["trash_pedal_broken"] = "Abgebrochenes Pedal",
        ["toilet_brush"] = "Klobürste",
        ["plunger"] = "Pümpel",
        ["vent_grille"] = "Lüftungsgitter",
        ["ceiling_lamp"] = "Deckenleuchte",
        ["coin"] = "50-Cent-Münze",
        ["door_knob"] = "Drehknauf",
        ["mirror_shard"] = "Spiegelscherbe",
        ["spring_rod"] = "Federstange",
        ["floor_water"] = "Pfütze",
        ["paper_holder_fallen"] = "Halterstück",
        ["paper_holder_rest"] = "Halterrest",
        ["wall_holes"] = "Dübellöcher",
        ["ashtray"] = "Aschenbecher",
        ["socket"] = "Steckdose",
    };

    public static string LabelForViewpoint(string name) => ViewpointLabels.GetValueOrDefault(name, name);

    /// <summary>Display name; a key "interactable@state" overrides it for that state.</summary>
    public static string LabelForObject(string interactable, string? state = null) =>
        state is not null && ObjectLabels.TryGetValue($"{interactable}@{state}", out var byState)
            ? byState : ObjectLabels.GetValueOrDefault(interactable, interactable);
}
