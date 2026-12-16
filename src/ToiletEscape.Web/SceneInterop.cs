namespace ToiletEscape.Web;

/// <summary>Viewpoint as reported by the Babylon scene (from the VP_* empties in Blender).</summary>
public sealed record ViewpointInfo(string Name, bool Start, string? Pose);

/// <summary>A clicked interactable object with its custom properties from Blender.</summary>
public sealed record PickInfo(string Node, string Interactable, Dictionary<string, string> Props);

// Display names of objects and viewpoints: obj.* / vp.* in wwwroot/i18n/content.{lang}.json (LanguageService).
