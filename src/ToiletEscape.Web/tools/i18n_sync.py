"""
Game content localisation: keeps wwwroot/i18n/content.{lang}.json in step with content.de.json and checks that
every text ID the game uses exists.

- content.de.json is the source: ID -> German line. Add new lines there (one entry per dialog line).
- Data (data/interactions.json, data/comments.json) and code hold only IDs; a multi-line text is one ID per
  line, joined with \\n ("door.knock.1\\ndoor.knock.2").
- For every other language: IDs missing there are added with an empty value (empty = German is shown), IDs no
  longer in German move to "_unused" (kept, nothing is lost), the order follows content.de.json.
- Errors: IDs used in the data or the code that content.de.json does not have (exit code 1).

Run after changing texts:  python src/ToiletEscape.Web/tools/i18n_sync.py
"""

import json
import os
import re
import sys
from collections import OrderedDict

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(WEB, "wwwroot", "data")
I18N = os.path.join(WEB, "wwwroot", "i18n")
LANGS = ["en", "fr"]
TEXT_KEYS = {"label", "text", "name", "back_label", "title", "next", "restart", "report_title", "footer", "use_fail"}


def ids_of(s):
    return [l.strip() for l in s.split("\n") if l.strip()]


def walk(node, out, key=None, all_strings=False):
    if isinstance(node, dict):
        for k, v in node.items():
            if not k.startswith("_"):
                walk(v, out, k, all_strings)
    elif isinstance(node, list):
        for v in node:
            walk(v, out, key, all_strings)
    elif isinstance(node, str) and (all_strings or key in TEXT_KEYS):
        out.extend(ids_of(node))


def load(path):
    return json.load(open(path, encoding="utf-8"), object_pairs_hook=OrderedDict)


def main():
    de = load(os.path.join(I18N, "content.de.json"))
    keys = [k for k in de if not k.startswith("_")]

    used = []
    walk(load(os.path.join(DATA, "interactions.json")), used)
    walk(load(os.path.join(DATA, "comments.json")), used, all_strings=True)
    home = open(os.path.join(WEB, "Pages", "Home.razor"), encoding="utf-8").read()
    used += re.findall(r'(?<!L\.T\()"(dialog\.[a-z0-9_.]+)"', home)   # content IDs, not UI keys (L.T)
    missing = sorted(set(u for u in used if u not in de))
    for m in missing:
        print(f"ERROR: ID not in content.de.json: {m}")

    for lang in LANGS:
        path = os.path.join(I18N, f"content.{lang}.json")
        old = load(path) if os.path.exists(path) else OrderedDict()
        unused = OrderedDict(old.get("_unused", {}))
        new = OrderedDict()
        new["_doc"] = old.get("_doc", f"Game content, {lang}. Keys = IDs from content.de.json; empty = German is shown.")
        for k in keys:
            new[k] = old.get(k, unused.pop(k, ""))
        for k, v in old.items():
            if not k.startswith("_") and k not in de and v:
                unused[k] = v
        if unused:
            new["_unused"] = unused
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(new, f, ensure_ascii=False, indent=1)
            f.write("\n")
        empty = sum(1 for k in keys if not new[k])
        print(f"content.{lang}.json: {len(keys) - empty}/{len(keys)} translated" + (f", {empty} empty" if empty else ""))

    unreferenced = [k for k in keys if k not in set(used) and not k.startswith(("obj.", "vp."))]
    if unreferenced:
        print(f"note: {len(unreferenced)} IDs in content.de.json are not used by the data: {', '.join(unreferenced[:8])}"
              + (" ..." if len(unreferenced) > 8 else ""))
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
