"""
itch.io build: publishes the Blazor app (Release) and packs it as an HTML5 zip for itch.io.
- index.html at the zip root, <base href="./"> (itch serves the game from a sub folder in an iframe)
- no precompressed .br / .gz copies (itch serves files as they are) and no source maps
Result: build/out-of-order-itch.zip (upload as "HTML", tick "This file will be played in the browser").

Run:  python src/ToiletEscape.Web/tools/build_itch.py
"""

import os
import shutil
import subprocess
import zipfile

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(WEB))
BUILD = os.path.join(ROOT, "build")
PUBLISH = os.path.join(BUILD, "publish")
SITE = os.path.join(BUILD, "itch")
ZIP = os.path.join(BUILD, "out-of-order-itch.zip")
DROP_EXT = (".br", ".gz", ".map")
ITCH_MAX_FILES = 1000


def main():
    for d in (PUBLISH, SITE):
        if os.path.isdir(d):
            shutil.rmtree(d)
    subprocess.run(["dotnet", "publish", "-c", "Release", "-o", PUBLISH], cwd=WEB, check=True)
    shutil.copytree(os.path.join(PUBLISH, "wwwroot"), SITE)

    dropped = 0
    for folder, _, files in os.walk(SITE):
        for f in files:
            if f.endswith(DROP_EXT):
                os.remove(os.path.join(folder, f))
                dropped += 1

    index = os.path.join(SITE, "index.html")
    html = open(index, encoding="utf-8").read()
    assert '<base href="/" />' in html, "base href not found"
    open(index, "w", encoding="utf-8").write(html.replace('<base href="/" />', '<base href="./" />'))

    count, size = 0, 0
    if os.path.exists(ZIP):
        os.remove(ZIP)
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for folder, _, files in os.walk(SITE):
            for f in files:
                path = os.path.join(folder, f)
                z.write(path, os.path.relpath(path, SITE).replace(os.sep, "/"))
                count += 1
                size += os.path.getsize(path)
    print(f"{count} files, {size / 1e6:.1f} MB unpacked, zip {os.path.getsize(ZIP) / 1e6:.1f} MB, "
          f"{dropped} .br/.gz/.map dropped -> {ZIP}")
    if count > ITCH_MAX_FILES:
        print(f"WARNING: itch.io allows at most {ITCH_MAX_FILES} files in an HTML upload")


main()
