using System.Net.Http.Json;
using Microsoft.JSInterop;

namespace ToiletEscape.Web;

/// <summary>
/// Language switch (de / en / fr), live without reload.
/// - UI strings: wwwroot/i18n/{lang}.json, key -> text (<see cref="T"/>).
/// - Game content: the data files (data/interactions.json, data/comments.json) and the code hold only IDs, one
///   per dialog line ("door.knock.1\ndoor.knock.2": paging, at_line steps and joined texts work on lines).
///   wwwroot/i18n/content.{lang}.json maps ID -> line for every language, German included (<see cref="C"/>).
///   Missing or empty: German, then the ID itself (shows up as a bug). Object names: obj.{interactable}
///   (obj.{interactable}@{state} for a state), viewpoints: vp.{name}. After adding lines to content.de.json:
///   tools/i18n_sync.py (adds them empty to the other languages, checks every ID the data uses).
/// </summary>
public sealed class LanguageService(HttpClient http, IJSRuntime js)
{
    private const string StorageKey = "toilet.lang";
    public static readonly (string Code, string Name)[] Supported = [("de", "Deutsch"), ("en", "English"), ("fr", "Français")];

    private Dictionary<string, string> ui = [];
    private Dictionary<string, string> uiFallback = [];
    private Dictionary<string, string> content = [];
    private Dictionary<string, string> contentDe = [];

    public string Current { get; private set; } = "de";
    public event Action? Changed;

    public async Task InitAsync()
    {
        uiFallback = await Load($"i18n/de.json");
        contentDe = await Load("i18n/content.de.json");
        string? saved = null;
        try { saved = await js.InvokeAsync<string?>("localStorage.getItem", StorageKey); } catch { /* no storage */ }
        var lang = saved is not null && Supported.Any(s => s.Code == saved) ? saved : await Preferred();
        await SetAsync(lang, persist: false);
    }

    public async Task SetAsync(string lang, bool persist = true)
    {
        ui = lang == "de" ? uiFallback : await Load($"i18n/{lang}.json");
        content = lang == "de" ? contentDe : await Load($"i18n/content.{lang}.json");
        Current = lang;
        if (persist)
        {
            try { await js.InvokeVoidAsync("localStorage.setItem", StorageKey, lang); } catch { /* no storage */ }
        }
        try { await js.InvokeVoidAsync("eval", $"document.documentElement.lang='{lang}'"); } catch { /* not important */ }
        Changed?.Invoke();
    }

    /// <summary>UI string by key; falls back to German, then to the key.</summary>
    public string T(string key) =>
        ui.TryGetValue(key, out var v) && v.Length > 0 ? v : uiFallback.GetValueOrDefault(key, key);

    /// <summary>Game content: IDs (one per line) -> text in the current language, German as fallback.</summary>
    public string C(string? ids)
    {
        if (string.IsNullOrEmpty(ids)) return "";
        var lines = ids.Split('\n');
        for (var i = 0; i < lines.Length; i++) lines[i] = Line(lines[i].Trim());
        return string.Join('\n', lines);
    }

    private string Line(string id) =>
        content.TryGetValue(id, out var t) && t.Length > 0 ? t
        : contentDe.TryGetValue(id, out var de) && de.Length > 0 ? de : id;

    /// <summary>Display name of an object; obj.{interactable}@{state} overrides it for that state.</summary>
    public string Object(string interactable, string? state = null) =>
        state is not null && contentDe.ContainsKey($"obj.{interactable}@{state}") ? Line($"obj.{interactable}@{state}")
        : contentDe.ContainsKey($"obj.{interactable}") ? Line($"obj.{interactable}") : interactable;

    /// <summary>Display name of a viewpoint (debug list).</summary>
    public string Viewpoint(string name) => contentDe.ContainsKey($"vp.{name}") ? Line($"vp.{name}") : name;

    private async Task<Dictionary<string, string>> Load(string url)
    {
        try
        {
            // string values only: "_unused" (an object of retired lines) and the like are skipped
            var raw = await http.GetFromJsonAsync<Dictionary<string, System.Text.Json.JsonElement>>(url + "?v=" + DateTime.UtcNow.Ticks);
            return raw?.Where(p => p.Value.ValueKind == System.Text.Json.JsonValueKind.String)
                       .ToDictionary(p => p.Key, p => p.Value.GetString() ?? "") ?? [];
        }
        catch { return []; }
    }

    private async Task<string> Preferred()
    {
        try
        {
            var prefs = await js.InvokeAsync<string[]>("eval",
                "(navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language || 'de'])");
            foreach (var p in prefs)
            {
                var code = (p ?? "").Split('-')[0].ToLowerInvariant();
                if (Supported.Any(s => s.Code == code)) return code;
            }
        }
        catch { /* no browser info */ }
        return "en";
    }
}
