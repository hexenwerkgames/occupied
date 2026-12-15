using System.Net.Http.Json;
using Microsoft.JSInterop;

namespace ToiletEscape.Web;

/// <summary>
/// Language switch (de / en / fr), live without reload.
/// - UI strings: wwwroot/i18n/{lang}.json, key -> text (<see cref="T"/>).
/// - Game content (interactions, comments, labels) stays German in the data files, so the game logic exists once.
///   wwwroot/i18n/content.{lang}.json maps each German line to its translation (<see cref="C"/>); texts are
///   translated line by line, so joined and paged texts still find their lines. A missing or empty entry shows the
///   German line. Regenerate the tables after text changes: tools/i18n_extract.py (keeps existing translations).
/// </summary>
public sealed class LanguageService(HttpClient http, IJSRuntime js)
{
    private const string StorageKey = "toilet.lang";
    public static readonly (string Code, string Name)[] Supported = [("de", "Deutsch"), ("en", "English"), ("fr", "Français")];

    private Dictionary<string, string> ui = [];
    private Dictionary<string, string> uiFallback = [];
    private Dictionary<string, string> content = [];

    public string Current { get; private set; } = "de";
    public event Action? Changed;

    public async Task InitAsync()
    {
        uiFallback = await Load($"i18n/de.json");
        string? saved = null;
        try { saved = await js.InvokeAsync<string?>("localStorage.getItem", StorageKey); } catch { /* no storage */ }
        var lang = saved is not null && Supported.Any(s => s.Code == saved) ? saved : await Preferred();
        await SetAsync(lang, persist: false);
    }

    public async Task SetAsync(string lang, bool persist = true)
    {
        ui = lang == "de" ? uiFallback : await Load($"i18n/{lang}.json");
        content = lang == "de" ? [] : await Load($"i18n/content.{lang}.json");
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

    /// <summary>Game content: German text -> current language, line by line.</summary>
    public string C(string? german)
    {
        if (string.IsNullOrEmpty(german) || content.Count == 0) return german ?? "";
        var lines = german.Split('\n');
        for (var i = 0; i < lines.Length; i++)
        {
            var key = lines[i].Trim();
            if (content.TryGetValue(key, out var t) && t.Length > 0) lines[i] = t;
        }
        return string.Join('\n', lines);
    }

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
