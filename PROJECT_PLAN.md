# ToiletEscape – Projektplan

Titel: **„Out of Order“** (früherer Arbeitstitel „Besetzt“)
Teil einer 12-teiligen Spieleserie zum Thema Mobbing am Arbeitsplatz (Teile haben jeweils eigenes Gameplay, kein gemeinsames Tech-Fundament).

Stand: 2026-12-13

---

## 1. Prämisse

- Ego-Perspektive. Kollegen haben den Spieler „aus Spaß“ in der Büro-Toilette eingesperrt.
- Vorbereitung der Kollegen: Innen-Drehknauf abgeschraubt (nur Vierkant-Stift übrig), von außen per Notentriegelung abgeschlossen, Keil unter die Tür (Tür öffnet nach außen). Knauf ins Klo geworfen, Klo mit Klopapier verstopft.
- Handy liegt am Schreibtisch.
- Spannungsmechanik: Licht am Bewegungsmelder – nach ~40 s ohne Bewegung dunkel.

## 2. Raum

- 1,30 × 1,30 m, Deckenhöhe 2,40 m (Rasterdecke). Soll sehr beengt wirken.
- Inhalt: WC (Unterputz-Spülkasten mit Drückerplatte), Waschbecken (mit Eckventil), Spiegel (hängt schief), Seife, Klopapierhalter mit Rolle, Mülleimer (Tretpedal), Klobürste, Pümpel, Lüftungsgitter (Decke über WC), Deckenlampe, Tür mit Spalt unten.
- Mülleimer-Inhalt: Papierhandtücher, die selbst getöpferte Lieblingstasse des Spielers mit Namen drauf (seit zwei Wochen aus der Teeküche verschwunden, Edit 025), Haargummi, zerknüllter Ausdruck (Meme über den Spieler).
- **Unter dem Pümpel: 50-Cent-Münze.** Der Pümpel klebt per Unterdruck am Boden; wer ihn hochreißt, löst die Lampen-Kaskade aus (Stiel trifft Deckenlampe).

```text
                 Nord (Vorwand)
        Lüftungsgitter (Decke, über WC)
     ┌───────────────────────────────┐
     │         ┌───────┐ Klopapier   │
     │         │  WC   │ Bürste      │
  T  [         └───────┘             │
  Ü  [                     ┌───────┐ │ Spiegel
  R  [                     │Waschb.│ │ (Ostwand)
     │                     └───────┘ │
     │ Mülleimer            Pümpel   │
     └───────────────────────────────┘
                     Süd
```

## 3. Steuerung / Kamera

- Kein freies Gehen. Feste Standpunkte, weiche Übergänge. Touch und Maus gleichwertig.
- **Umsehen-Pad** unten rechts (Daumenzone), Kreuz wie bei Dungeon Crawlern, aber ohne Gehen: ↶ ↷ drehen um 90° (nur an Standpunkten mit `turn`, sonst gedimmt), ▲ ▼ neigen um 35°, Mitte = geradeaus. Tastatur: Pfeile/WASD, Leertaste = geradeaus, Esc = zurück. Freies Umsehen: Rechtsklick + Ziehen (Desktop), optional „Ziehen zum Umsehen“ (Touch).
- **Ohne Maus spielbar:** Tab / Umschalt+Tab wählt reihum die sichtbaren Objekte (links → rechts), Enter öffnet das Aktionsmenü; im Menü 1–9 direkt, ←/→ bzw. A/D (auch ↑/↓) bewegen den Fokus, Enter/Leertaste ausführen, Esc = Abbrechen.
- Ereignis-Kamera: kurzer Blick zum Geschehen (`watch`), danach automatisch zurück zur vorherigen Blickrichtung; Taumler (`stagger`) als einmaliger gedämpfter Ausschlag. Zentrieren setzt die Kamera hart auf den Standpunkt zurück. Drehen rastet auf das 90°-Raster des Standpunkts ein (auch nach einem `watch`); Spielereingabe bricht Ereignis-Kamera, Rückblick und Taumler ab. `camera.updateUpVectorFromRotation = true` ist Pflicht: sonst übernimmt Babylon beim Roll des Taumlers einen schiefen Up-Vektor dauerhaft.
- „Runterschauen“ (▼) und „Runterklettern“ (Zurück-Button) bewusst getrennt – sonst steigt man versehentlich vom Klodeckel.
- **Interaktion:** Objekt antippen/anklicken → Aktionsmenü am unteren Rand (z. B. WC: Ansehen / Spülen / Draufklettern). Keine Standpunkt-Buttons; Orte erreicht man über Objekte.
- **Zurück:** klarer Button unten mittig (z. B. „Runterklettern“ auf dem Klodeckel, „Aufstehen“ in gebückten Ansichten); man schaut danach in Richtung des zuletzt Betrachteten.
- Daten: `wwwroot/data/interactions.de.json` (Ansichten, Zurück-Ziele, Aktionen pro `interactable`).
- Standpunkte: Mitte (Start), vor Waschbecken, gebückt am Mülleimer/Klo, am Türspalt (Boden), auf Klodeckel stehend.
- FOV ~60°, Augenhöhe 1,60 m.
- Art Style: nicht extrem detailliert, eher realistisch.

## 4. Kern-Designprinzip: Eskalation (inspiriert vom Loriot-Sketch „Das Bild hängt schief“)

- Jede gut gemeinte Handlung hat eine Nebenwirkung. Der Raum wird nach und nach zerstört – unbeabsichtigt, unvermeidbar.
- **Zerstörung ist Fortschritt:** Was kaputtgeht, wird zum Werkzeug.
- Kaskaden sind **geskriptet** (festes Ergebnis, kein Softlock), Physik nur für die Darstellung.
- Loriots Namen/Originaltexte nicht im Spiel verwenden; Prinzip als Hommage ok.

### Kaskaden (Entwurf)

| Auslöser | Kaskade | Ergebnis |
|---|---|---|
| Spiegel geraderücken | Schraube fällt in Abfluss, Spiegel kippt, streift Seifenschale, Seife auf Boden, Spiegel ins Becken, Ecke bricht | Spiegelscherbe |
| Klopapier abreißen (klemmt) | Halter reißt aus der Wand, Federstange springt weg | Stange, Feder, Loch in Wand |
| Pümpel löst sich ruckartig (vom Boden oder aus dem Klo) | Stiel trifft Deckenlampe, hängt am Kabel | Vom Boden: Münze frei · aus dem Klo: Klo teils frei · Lampe hängt (Gefahr) |
| Auf Klodeckel steigen | Scharnier bricht, Fuß rutscht ab, Knie löst Spülung aus | Höhe, Wasser steigt (wenn verstopft) |
| Waschbecken als Stufe/Stütze | Becken löst sich, Rohr bricht, Fontäne | Höhe, Flut-Timer |
| Mülleimer-Pedal | Deckel schnellt hoch, Pedal bricht ab (Edit 027) | Müll durchsuchbar, danach nur noch von Hand |
| Mülleimer als Hocker | Hält einmal, bricht beim zweiten Mal | Höhe (einmalig) |
| Seife nass machen (trocken, rissig) | Flutscht aus den Fingern, Querschläger: Südwand, Westwand, Boden, Vorwand, bleibt halb im Putz stecken | Nichts (roter Hering), vier gesprungene Fliesen, Loch in der Wand |
| Lüftungsgitter öffnen | Deckenplatte hebt sich, Staub, Fundstück fällt | Stimmen der Kollegen hörbar, Fundstück |

## 5. Nicht-linearer Fortschritt: Bedürfnisse mit mehreren Quellen

| Bedürfnis | Quellen |
|---|---|
| Vierkant drehen | Knauf aus Klo · Vierkantrohr vom Papierhalter (aufpressen) · Haargummi um den Vierkant + Federstange (drei Versuche, umgesetzt) |
| Schrauben lösen | Münze (unter dem Pümpel) · Spiegelscherbe · Fingernagel (bricht) |
| Haken | Büroklammer · Feder vom Papierhalter · Bügel aus Mülleimer |
| Stiel | Klobürste · Pümpel · Stange vom Papierhalter |
| Höhe | Klodeckel · Mülleimer (einmal) · Waschbecken (löst Flut aus) |
| Keil weg | Stiel durch Türspalt · Tür mit Anlauf · Flutwasser schwemmt Keil weg |
| Flut stoppen | Eckventil (Münze/Scherbe) · Ventil hinter Drückerplatte · Tür öffnen |

## 6. Tod / Fail-States

1. **Ertrinken:** Waschbecken abgerissen oder Dauerspülung bei verstopftem Klo. Türspalt ist abgedichtet (durchweichte Papierhandtücher/Müllbeutel vorgerutscht, oder Kollegen haben von außen abgeklebt „damit es nicht stinkt“). Zeitraffung ~3–4 min. Klodeckel verschafft Zeit.
2. **Stromschlag:** Herunterhängende Lampe fällt ins Wasser, während Spieler im Wasser steht.
- Neustart mit trockenem Kommentar, kein Pathos.

## 7. Narrative & Thema

- Spiegel als innere Stimme: beschlägt (warmes Wasser) → erst verinnerlichte Abwertung („Stell dich nicht so an“, „War doch nur Spaß“).
- Kein „du bist nicht allein“: Die Spielfigur ist allein (User-Entscheidung). Fundstück im Lüftungsschacht: Büroklammer mit aufgeklebten Kulleraugen („Sie guckt mich an. Immerhin einer.“), wird zum Festklemmen der Spültaste gebraucht.
- Lüftungsschacht: Gespräche der Kollegen hörbar (Hinweis auf Knauf im Klo).
- Ton: Ekel-Humor ok, aber das Lachen der Kollegen darf nicht kippen – Spielfigur findet es nicht witzig.
- **Ende von Teil 1 (User-Entscheidung 2026-12-14):** Tür geht auf – draußen ist es dunkel. Die Kollegen sind im Feierabend und haben das Büro abgeschlossen; keiner hat gemerkt, dass die Spielfigur noch da ist.
- Abspann ohne „Ende von Teil 1“ und ohne „Es war ja niemand drin“ (beide Enden, User-Entscheidung 2026-12-15).
- **Keine Konfrontation** mit Kollegen/Chefin (User-Entscheidung). Twist: Auch hinter der Tür ist noch kein Ausweg.
- Sobald der Riegel offen ist (Knauf oder Halter), hört das Lachen draußen auf, kurz danach geht das Flurlicht aus (Lichtstreifen unter der Tür verschwindet; Visual `corridor`, Zustand `door: unlocked`). Klopfen/Lauschen danach: Stille.

## 8. Technik – Stand der Entscheidung

**Offen: Unity vs. Blazor + Babylon.js.**

- Unity-Vorteile: Timeline/Physik im Editor, Lightmapping, Plattformen, Team-Know-how.
- Babylon-Vorteile: kleiner Build (~3–6 MB vs. Unity WebGL ~10–40 MB), schnelles Laden, Web-Einbettung.
- Portierung Unity → Babylon = Neuentwicklung (nur Modelle/Layout/Design-Wissen übertragbar). Unity nur als bewusster Wegwerf-Prototyp (1–2 Wochen) sinnvoll.
- Vorschlag: Unity-WebGL-Build früh messen, dann entscheiden.

### Wenn Blazor + Babylon.js

- Blazor WASM (C#): Spiellogik, Zustände, Kaskaden-System, Inventar, Wasserstand, UI.
- Babylon.js (TS) + Havok: Rendering, Physik, Kamera, Wasser-Shader. Interop grob halten (Events hoch, Befehle runter, nichts pro Frame).
- „Level-Editor“-Pipeline:
  1. **Blender** = Layout, Licht backen (Cycles), Bruchstücke (Cell Fracture), Custom Properties → glTF `extras` → Babylon `metadata`. Standpunkte als Empties `VP_*`.
  2. **Babylon Inspector** für Live-Tweaks.
  3. **Blazor Dev-Panel**: Kaskaden als JSON (Steps mit Zeit, Aktion, Ziel), abspielen/Zeitlupe/Timing-Regler, Objektzustände setzen, Bedürfnis-Graph zur Softlock-Erkennung.

## 9. Blender-Mockup & Assets

- Blender: `E:\Games\Steam\steamapps\common\Blender\blender.exe` (5.3.1, Steam).
- **Master ist `blender/toilet_room.blend`.** Der Raum wird nicht mehr neu generiert. `build_room.py` war der initiale Generator und verweigert das Überschreiben (nur mit `-- --force`).
- Änderungen: als einmalige, nummerierte Edit-Scripts in `blender/scripts/edits/` (z. B. `001_door_west_wall.py`), die die Master-Datei öffnen, gezielt ändern, speichern und `export/toilet_room.glb` neu exportieren. Oder manuell in Blender.
- Vorschau: `blender -b --factory-startup --python blender/scripts/render_views.py` (liest Standpunkte aus den `VP_*`-Empties, speichert nicht; Cycles GPU/OptiX, ~35 s) → `blender/renders/`.
- Gemeinsame Helfer: `blender/scripts/common.py`.
- Koordinaten (Blender): X = Ost, Y = Nord, Z = oben. Raum innen x/y 0..1,3, z 0..2,4.
- Layout: WC Nord vor Vorwand (y 1,12–1,3, Höhe 1,2 m, Ablage oben) · Waschbecken + Spiegel Ost · **Tür West** (gegenüber Waschbecken, Öffnung y 0,325–1,075, Drücker am Südende, öffnet nach außen) · Mülleimer SW-Ecke · Klobürste rechts neben WC unter dem Papierhalter · Pümpel SO-Ecke neben Waschbecken · Lüftung Decke über WC · Lampe Rasterdecke Mitte.
- **Entscheidung:** Wand-WC mit Unterputz-Spülkasten (Vorwand + Drückerplatte) – passt besser als das heruntergeladene Stand-WC-Asset. WC wird selbst modelliert/verfeinert.
- **Asset-Quelle:** `E:\_Hexenwerk\2026\Workfiles\ToiletEscape` (vom User heruntergeladene Free-Assets, Sammelordner). Nur tatsächlich verwendete Assets werden ins Projekt übernommen (nach `blender/assets/`), Lizenz je Asset dokumentieren. Platzhalter im Script werden dann durch Asset-Import mit Einpassen in die Platzhalter-Bounding-Box ersetzt; Custom Properties bleiben am Objekt.

## 10. Web-Viewer (Blazor WASM + Babylon.js)

- Projekt: `src/ToiletEscape.Web` (.NET 10 Blazor WASM). 3D-Szene in TypeScript unter `src/ToiletEscape.Web/Scene/` (Babylon.js 9.39, esbuild → `wwwroot/js/scene.js`).
- Starten: `cd src/ToiletEscape.Web; dotnet run --launch-profile http` → http://localhost:5094/. `dotnet build` baut das Scene-Bundle bei geänderten `.ts`-Dateien automatisch mit (MSBuild-Target, `npm install` beim ersten Mal).
- Schneller iterieren: `cd Scene; npm run watch` und im Browser neu laden. Im Debug lädt Blazor `scene.js` mit Query-Parameter an der fingerprinted Import-Map vorbei, sonst blockiert der Integrity-Check ein neu gebautes Bundle.
- Szene kommt aus Blender: jeder glb-Export (`common.export_gltf`) kopiert `toilet_room.glb` nach `wwwroot/assets/`.
- Aufteilung: Babylon = Rendering, Licht, Kamera, Hover/Pick (meldet Objekt + Custom Properties). C# (`SceneInterop.cs`, `Pages/Home.razor`) = Anzeigenamen, „Klick auf Objekt → welcher Standpunkt“, UI.
- Licht: Neonpanel als breites Spotlicht nach unten (kalt, PCF-Schatten; Decke/Lüftung vom Direktlicht ausgenommen), Reflection-Probe (512, **linearSpace=true** – sonst doppelt gamma-dekodiert und Chrom wird schwarz; einmalig nach Shader-Compile + 10 Frames, `realTimeFiltering` für raue Materialien, M_Chrome mit environmentIntensity-Boost) als Umgebung, Hemi-Fill, Flurlicht + leuchtender Flurboden → Lichtstreifen unter der Tür. Spiegel = echte MirrorTexture. Post: SSAO, ACES, Bloom, Vignette.
- Look (User-Wahl aus fünf verglichenen Varianten, „Kontrast & Vignette“): Kontrast 1,5, Belichtung 0,95, starke weiche Vignette (5,5), Fülllicht 0,2, Umgebung 0,75. Verworfen: engerer Lichtkegel (zu dunkel mit grüner Lampe), kaltes Neonweiß, Kombination.
- **Kein Flackern** (User-Feedback: anstrengend) – auch kein animiertes Filmkorn. Licht ist an oder aus.
- Bewegungsmelder: Licht geht nach `motion_sensor_timeout` (40 s, aus Blender) ohne Eingabe aus, bei Bewegung wieder an.
- Fliesen: in Babylon prozedural (Canvas-Texturen, UVs aus Weltkoordinaten), weil Blenders prozedurale Materialien nicht im glTF landen. Später durch gebackene Texturen ersetzbar.
- Dev-Check: `cd Scene; node tools/shots.mjs [url] [outDir]` macht Screenshots aller Standpunkte mit lokalem Edge/Chrome (puppeteer-core). Debug-Hook im Browser: `window.__toilet` (`goTo`, `setLight`, `scene`).
- Offen: Bundle 7,7 MB (komplettes Babylon) → gezielte Imports; Fliesen-Normalmap; WC-Form.
- Textfenster: lange Texte werden an Zeilenumbrüchen in Seiten (≤ ~120 Zeichen) aufgeteilt, Klick/Enter/Leertaste blättert, kein automatisches Ausblenden.
- Spieler-Kommentare: `wwwroot/data/comments.de.json` (Keys = `interactable`-Property aus Blender). `click` = beim Anklicken, Varianten rotieren; `first_click` = einmalig beim ersten Anklicken, vor den Varianten (z. B. Spiegel); `event` = einmalig (z. B. `light_off_timer`). Anzeige als Dialogpanel unten mittig (`CommentBook` in `Comments.cs`). Engine-unabhängiges Format, später auch für Unity nutzbar.
- Spiellogik (erste Schicht, datengetrieben in `interactions.de.json`, Code `Interactions.cs`): Objekt-Zustände (`initial_state`), Aktionen mit Bedingungen (`if`, `has`, `lacks`) und Effekten (`set`, `give`, `take`), Darstellung pro Zustand (`visuals`: Nodes ein-/ausblenden, Deckel am Scharnier auf/zu). Inventarleiste unten links, Gegenstände antippen → Beschreibung. Umgesetzt: Klodeckel auf/zu, Spülen (beide Deckelzustände, noch ohne Flut), Wasserhahn mit Wasserstrahl, Seife/Bürste nehmen, Pümpel (2× ziehen → Münze frei), Mülleimer-Pedal (bricht ab, Edit 027) + Durchsuchen. Eskalationen (Edit 012): Pümpel losreißen → Stiel trifft Spiegel, Spiegel stürzt (Edit 013: Rigid-Body-Simulation in Blender – Glas mit brechbaren Constraints an der Platte, Kollision mit Becken/Hahn/Siphon/Wänden/Klo, gebacken als glTF-Animation `MirrorFall`, Visual `play`; die Kamera dreht sich per `watch` zum Becken), bis zum ersten Aufprall (Hahn) fällt eine intakte Scheibe, erst dann wird gegen Bruchstücke getauscht und die Klebung kann brechen (2-Pass-Simulation); Pümpel ist Kollisionskörper, damit die Münze frei bleibt; Seed 3 gewählt; Scherben im Becken und auf dem Boden (Scherbe aufhebbar); Spiegel gerade rücken → hängt zur anderen Seite schief → beim zweiten Mal fällt er (Loriot); Klopapier abreißen → ganzer Halter reißt aus der Wand, Federstange liegt im Raum, abgerissener Halter aufhebbar (Vierkantrohr, später für den Vierkant). Mit offenem Deckel pümpeln → Türknauf klebt am Pümpel; Knauf auf den Vierkant → Schloss offen, Tür klemmt von außen (Keil, offen). Lüftungsgitter mit Münze oder Scherbe aufschrauben (auf dem Klodeckel) → Büroklammer mit Kulleraugen, Lauschen → Hinweis „Knauf im Klo“. Edit 015: Bürstenhalter hohl (0,25 m), brauner Bürstenkopf `Brush_Head` sichtbar, Kaffeebecher im Mülleimer glatt (weiß, brauner Papierring). Wasser (`Water.cs`, Tick 250 ms, Nodes `Sink_Water`/`Floor_Water` mit Pegel-Tabellen als glTF-Extras, `setLevel`): Hahn auf + Abfluss offen → kleine Pfütze um den Abfluss; Abfluss mit Klopapier/Papierhandtüchern verstopft → Becken füllt sich in ~30 s, läuft über, Bodenpfütze wächst (derzeit bei 60 % gedeckelt). Edit 016: Pümpel in der Schüssel (`ToiletPlunger`, initially_hidden) – Visual `plunge` (3× drücken, rausziehen), `carry` hebt den Drehknauf mit raus; Aktionen haben dafür ein eigenes `visual`. Der Pümpel bricht dabei → Holzspan. Edit 017: Drehknauf auf dem Vierkant (`Door_KnobMounted`). Edit 018: Tür am Scharnier (Teile als Kinder), Holzkeil außen unter der Tür (`Door_Wedge`/`Door_WedgeAway`).
Ausweg (zwei Wege je Schritt): Riegel öffnen mit Drehknauf (aus dem Klo, gepümpelt) **oder** mit dem Vierkantrohr des Halters (einen Hauch zu eng, mit dem Handballen aufpressen). Seife ist ein roter Hering: trocken und rissig, Einseifen staubt nur; nass gemacht flutscht sie weg (Edit 021, s. u.). Keil wegschieben vom Türspalt aus mit Federstange **oder** Holzspan (Bürste, Pümpel, Halter zu dick, Scherbe zu kurz). Tür öffnen → Ende-Screen (`ending` in interactions.de.json: Text, Hausmeister-Protokoll aus den Zuständen, „Spiegel: hing schief.“, Ende von Teil 1, Neustart). Der Drücker bewegt nur die Falle; abgeschlossen ist der WC-Riegel, dessen Drehknauf die Kollegen ins Klo geworfen haben.
Büroklammer (mit Kulleraugen) im Lüftungsschacht: nach dem Aufschrauben nur mit der Klobürste zu angeln (Arm zu kurz, Federstange zu kurz, Pümpel zu dick). Klobürste nach dem Pedal-Gag: „Hinter das Klo greifen“.
Flut: Becken läuft über → Pfütze bedeckt den Boden (~40 s) → Raum füllt sich mit 1,2 cm/s (`Floor_Water` mit t > 1 = Meter über dem Boden). Warnungen bei Knöchel/Knie/Hüfte/Kinn, trüber Farbverlauf in den letzten 30 cm, Wasser über Augenhöhe (Standpunkt-abhängig, auf dem Klodeckel später) → Game Over (`game_over`). Hahn zu stoppt den Anstieg, das Wasser bleibt stehen. Ertrinken zählt ab Steh-Augenhöhe (1,6 m bzw. höher auf dem Deckel): kniend/liegend im steigenden Wasser steht die Figur automatisch auf ("bis zur Nase"). Steht Wasser im Raum (`room_water: deep`, > 3 cm), ist der Türspalt nicht erreichbar ("müsste tauchen"). Abschöpfen: "Mit der Tasse ins Klo schöpfen" (an `floor_water` und `toilet`, `do: bail`, −12 cm pro Aktion) nur mit Tasse, freiem Abfluss (Bürste), offenem Deckel, Hahn zu und normaler Spülung; sonst passende Absagetexte. Verhindert den Softlock am Türspalt nach einer Flut.
Edit 019: Schäden durch den Spiegelsturz an den echten Kontaktpunkten der Simulation (am Ende nicht von Scherben verdeckt): Risse als Decal-Streifen übers Becken und über mehrere Bodenfliesen (zeitversetzt eingeblendet), Bruchstück aus dem Beckenrand (`Sink_Chunk`). Wer das gesprungene Becken danach anfasst (`touch` in interactions.de.json: Nebenwirkung jeder Aktion außer Ansehen), bricht das Stück ab; das Becken läuft dann früher über (80 %). Deckenleuchte: beim Angeln im Schacht schwingt der Bürstenstiel dagegen, oder man tippt vom Klodeckel aus dagegen → Abdeckung hängt schief, Licht gedimmt, grünlich, nur von einem Ende (ruhig, kein Flackern). Edit 020: Bürste hinterm Klo – entfallen (Pedal-Gag gestrichen, Objekte `Brush_*_Behind` bleiben ungenutzt im .blend).
Edit 021: Seifen-Querschläger. „Seife nass machen“ (Hahn offen, Seife im Inventar) → `SoapShot_Soap` fliegt ballistisch zwischen festen Einschlagpunkten (Südwand, Westwand neben der Tür, Bodenfliese, Vorwand links vom Klo; Pfade meiden Props und die Standpunkte Waschbecken/Mitte) und bleibt halb im Putz der Südwand stecken (0,45 / 0 / 1,45, über den Fliesen), wackelt nach wie ein Wurfpfeil. Je Fliesen-Einschlag: Risse (auf die getroffene Fliese begrenzt), Mörtelkrater, Fliesensplitter fallen zu Boden; am Loch Putzring, Haarrisse, Krümel. Alles eine glTF-Animation `SoapShot` (Sichtbarkeit über Skalierung), Kamera-`watch` aufs Loch über eigenen Zustand `wall_hole` (delay 0,8 s, Einschlag bei 1,29 s). Keine Ohnmacht (User-Entscheidung).
Edit 022: Abflussloch im Klo (`Toilet_DrainHole`, hintere Schräge), `Toilet_Water` mit Pegel-Tabelle (0 normal, 0,5 verstopft, 1 randvoll), Pfütze `Floor_WaterToilet` vor dem Klo. Klo als zweite Flutquelle: Büroklammer (aus dem Lüftungsschacht) hinter die Spültaste klemmen (`toilet_flush: jammed`) + verstopft (`toilet_drain: clogged`, Startzustand) → Schüssel läuft in ~12 s voll, dann über; Raum steigt pro überlaufender Quelle (beide = doppelt so schnell). Stoppen: Büroklammer rausziehen (auch vom Wasser aus) oder mit der Klobürste freistochern (erst wenn der Knauf raus ist). Wieder verstopfen: Klopapier/Papierhandtücher reinstopfen.
Edit 013 überarbeitet: Glaskeile je in vier Teile geteilt (Scherben etwa halb so groß), große Scherbe `MirrorShard` unverändert; Spiegel zerbricht beim ersten Aufprall vollständig, keine Rückwand/kein Rahmen mehr (User-Entscheidung; die Platte ist nur noch unsichtbarer Träger in der Simulation und wird gelöscht); Seed 11 (große Scherbe am Boden an der Südwand, Münze frei); Delays Becken 0,89 s / Boden 1,27 s. Edit 019 nimmt den ersten Bodenkontakt einer Scherbe, falls die Platte den Boden nicht trifft. Wackelndes Becken: Klopapier abreißen → Spieler stolpert gegen das Becken (`sink_damage` = `loose`, `tug` am Becken). Fällt der Spiegel danach aufs wacklige Becken, bricht es mit (Bruch-Visual mit delay 2,4 s, nach dem Spiegelsturz). Ist das Becken schon gesprungen, bricht es beim Abreißen sofort. Bruch-Visual hängt an den Aktionen (nicht am Zustand), damit der Delay je Auslöser passt.
Edit 023 (Hilfsmodul `blender/scripts/rb_sim.py`): Waschbecken bricht. Gesprungenes Becken anfassen → hintere Hälfte bricht entlang der Risse ab, kippt, zerspringt am Boden in drei Teile (Rigid Body, Track `SinkBreak`); Spiegelscherben im Becken fallen mit (zweiter Track). Ersetzt das kleine Randstück aus Edit 019. Gebrochenes Becken hält kein Wasser: Hahn auf → läuft direkt auf den Boden (Flut ohne Verstopfen).
Edit 024: Klodeckel bricht, nachdem die Büroklammer mit der Bürste aus dem Schacht geangelt ist: Knack, Spieler springt runter (VP_Center), Deckel bricht sternförmig vom Trittpunkt, der Absprung wirft die vier Keile nach außen über den Sitzrand auf den Boden (Seed 26; hintere Keile seitlich, weil dahinter der Spülkasten ist), am Scharnier bleibt ein Stumpf – die Schüssel bleibt frei fürs Pümpeln (Track `LidBreak`). Danach kein Hochklettern mehr (Lüftung/Lampe/Lauschen nicht mehr erreichbar).
Edit 026: Klobürste klebt fest – erstes „Nehmen“ ruckt nur (`brush_pull` = `tugged`), zweites reißt sie raus: 60 braune Tropfen fliegen ballistisch aus dem Halter an Süd-, Ost-, Westwand (neben/über der Tür), Vorwand und Nordwand über der Ablage, Spritzer-Decals mit Satelliten (Track `BrushSplat`). Edit 027: Mülleimer-Pedal bricht beim Treten ab (`bin_pedal` = `broken`, `TrashBin_PedalBroken` liegt neben dem Eimer); Deckel danach nur noch „mit der Hand öffnen“. Der alte Gag (Deckel trifft Bürstenhalter) ist gestrichen – Eimer und Halter stehen 1,2 m auseinander.
Edit 028: beschädigte Deckenleuchte zeigt Riss und Splitter: Risslinien und ausgebrochenes Loch auf der Unterseite des Diffusors (Kinder von `Lamp_Panel`, kippen mit), sechs kleine Diffusorsplitter fallen auf den Boden (Track `LampBreak`).
Inventar: 4er-Raster unten links (gegenüber dem Steuerkreuz), neue Reihen stapeln sich nach oben, bereits gesammelte Items bleiben an ihrem Platz; kein Scrollbalken mehr. Slots zeigen nur das Bild, der Name erscheint erst beim Antippen im Dialog.

Item-Icons: `blender -b --factory-startup --python blender/scripts/render_icons.py [-- item_id ...]` (liest den Master, speichert ihn nicht). Gerendert aus den Szenen-Meshes; Büroklammer, Haargummi, Ausdruck und Stielsplitter gibt es nur im Inventar und werden fürs Icon im Skript modelliert. Lange Items (Bürste, Pümpel, Stielsplitter, Federstange) liegen diagonal und laufen von einer nahen Perspektivkamera weg, damit der Kopf groß bleibt. Ausgabe: `blender/renders/items/*.png` (512 px, transparent, zum Nachbearbeiten), `wwwroot/img/items/*.png` (192 px, im JSON-Feld `icon`), `blender/item_icons.blend` (je Item eine Collection mit Kamera; wird bei jedem Lauf überschrieben, eigene Änderungen dort also unter anderem Namen speichern). Nachbearbeitete PNGs nach `wwwroot/img/items/` kopieren, ein erneuter Skriptlauf überschreibt sie.

Edit 032: Seife liegt schräg auf der Ablage hinter dem Hahn (freie Seite; auf der alten Stelle landen beim Spiegelsturz zwei Glasstücke), Längsseite zum Beckenausschnitt.

Edit 033: Papierhandtücher im Mülleimer zerknüllt statt Low-Poly (viele abgerundete Facetten, eingedrückte Knicke, feine Knitter; ~5000 Dreiecke je Knäuel). Der Ausdruck im Icon ist ebenfalls feiner und weicher geknickt.

Edit 034: Der Klopapierhalter bricht beim Aufprall. `PaperHolder_Fallen` ist nur noch das L-Stück (halbe Platte mit Arm, Item „Halterstück“, Platte dient als Kurbel), `PaperHolder_FallenRest` (Interactable `paper_holder_rest`, „Halterrest“) bleibt mit plattgedrücktem Arm liegen. Beide Teile fliegen beim kräftigen Ziehen Richtung Spieler und liegen vor dem WC, frei von Becken- und Deckeltrümmern (vorher steckte der Halter halb im WC und halb im Boden).
Edit 029: Drehknauf als WC-Olive (runder Kragen, flaches eckig-ovales Griffstück) – in der Schüssel flach liegend, an der Tür beim Aufstecken waagrecht (zu) und per Scharnier-Visual 90° auf senkrecht (offen). Dritter Weg: Haargummi um den Vierkant wickeln (`square_spindle: wrapped`), dann Federstange aufstecken und drehen, erst beim dritten Versuch offen (`rod_turn` 0/1/2/done). Pümpel-Rest heißt jetzt „Stielsplitter“. `Door_KnobMounted` ist Kind von `Door` und schwingt beim Öffnen mit. Türdrücker ist Alias der Tür (gleiches Menü, Kommentar `door_handle@unlocked`).
Edit 031: Klobürste in der Schüssel (`ToiletBrushStir`, wie der Pümpel aus Edit 016, initially_hidden). „Mit der Klobürste stochern“ zeigt sie per `plunge`-Visual und färbt das Klowasser braun (Zustand `toilet_water: brown`, Runtime-Visual `tint` blendet die Grundfarbe über 2,5 s; `[]` = Originalfarbe). Spülen bei freiem Abfluss → `clear`. Jedes weitere Stochern färbt dunkler: `brown` → `browner` → `brownest` (dann bleibt es so, eigene Texte je Stufe). Das Wasser wird dabei auch trüber: `tint` nimmt optional einen vierten Wert (Deckkraft, 0,8 / 0,9 / 0,97; `[]` stellt Farbe und Deckkraft zurück).
Edit 030: Seife zehnmal aus der Wand ziehen (`soap_pull` 0–9, Texte steigern sich, ab dem ersten Ziehen Riss `PlasterCrack_1`, ab 5 zusätzlich `PlasterCrack_2`; die Seife zuckt nur minimal, `tug_scale` 0.08) → beim zehnten Mal fällt ein großer Teil des Putzes über den Fliesen ab (x 0,33–0,98, z 1,23–2,25; 18 Platten, Rigid Body, Track `PlasterFall`), dahinter alte rote Backsteine (Läuferverband, fünf Farbtöne) – die Seife steckt jetzt zwischen zwei Ziegeln. `Wall_South_Stripped` ersetzt `Wall_South`; Bürstenspritzer auf dem Stück werden mit ausgeblendet. Runtime: in einem Visual gilt jetzt `hide` nach `show` (Ausnahmen von Wildcards möglich). Backsteinwand klickbar („Kein Ausweg. Nur Ziegel.“).
Wasser-Feedback (Runtime, `Scene/src/water.ts`, kein Blender-Edit): Alle Wasserflächen (Raumflut, Klo, Waschbecken) bekommen per Material-Plugin Ringwellen (bis 16 je Gruppe, Höhe im Vertex-Shader, Normale im Fragment-Shader). Auslöser: Waten (alle 0,11 m) und Drehen (alle 0,5 rad) ab 3 cm Wassertiefe, Greifen nach Dingen im Wasser, Schöpfen, Pümpel/Bürste. Pümpel: pro Stoß eine stärker werdende Spritzkrone plus Ausreißer, beim Herausziehen eine Wasserfontäne mit Schwall über den Rand; Wasserspiegel hebt sich beim Drücken. Bürste: kleinere Spritzer und Wirbel. Tropfen sind Thin Instances (max. 480, zu Tropfen gestreckt, Schwerkraft, Physik-Schritt auf 1/30 s gedeckelt). Auf trockenem Boden hinterlassen sie ovale Nassflecken, die in 9–14 s vom Rand her trocknen. Schüssel und Flut sind getrennt, solange der Flutpegel zwischen Unterseite und Rand des WCs liegt: Die Flutfläche bekommt dann zur Laufzeit ein feines Polar-Gitter mit Loch über der Schüsselöffnung (sonst schiene sie durchs Klowasser und würde beim Hover mit hervorgehoben), Raumwellen enden dort, Greifen in die Schüssel wellt das Klowasser. Über dem Rand ist alles ein Wasser. Wellen beim Klick ins Wasser sitzen am getroffenen Punkt. Test: `node tools/water_shots.mjs <url> <ausgabeordner>`. Aufprall eines Strahls im Wasser (Hahn, Überlauf, gebrochenes Becken): Aufprallzone im Shader (`rippleJet`, 2 Slots je Wasser) – Mulde unter dem Strahl, Wulst ringsum, sechs um den Strahl kreisende, pulsierende Wasserbuckel, weißer Schaum; Kranz aus dicken Tropfen plus feine Gischt; nur alle 0,3 s eine weiche Welle nach außen. Landende Tropfen setzen höchstens alle 0,12 s einen Ring und nie in der Aufprallzone (vorher hunderte Ringe pro Sekunde → Fingerabdruck-Muster).
Edit 042: Abgebrochenes Pedal hat eigenes Interactable `trash_pedal_broken` (nur Ansehen, eigener Text; vorher Alias auf den Mülleimer mit dessen Menü). `ToiletPaperSheet` (Kind der Rolle): zwei Blätter hängen an der Wandseite der Rolle herunter, verschwinden mit der Rolle. Tassen-Glasur `M_MugGlaze` senfgelb, Icon neu gerendert.
Menü: Schließen ist ein dezentes ✕ (mit Esc-Hinweis) oben rechts statt einer Pille zwischen den Aktionen. Wasser ist per Tastatur wählbar (Raster-Picks über den Bildschirm, der Treffer nahe der Bildmitte zählt).
Edit 043: `FlushClip` – die Kulleraugen-Büroklammer steckt sichtbar am großen Spülknopf, solange die Spülung klemmt (`toilet_flush: jammed`); der Knopf bleibt dann 5 mm eingedrückt (Runtime-Visual `pressed`/`released`), beim Spülen wird er kurz gedrückt (`press`).
Spülen (`do: flush`, Water.Flush): frei → Schüssel wird leer gesaugt und läuft nach ~1,6 s wieder voll; verstopft → Pegel steigt auf 0,92 und sickert langsam ab; ab Pegel 0,8 (`toilet_level: brim`) schwappt es über (Pfütze vor dem WC +0,12, eigener Text). Viewer (`flush`-Visual): Luftblasen aus dem Abfluss (Thin Instances, max. 90, Render-Gruppe 1 über dem Wasser), Glucksen (Oberfläche wippt), Strudel-Wellen, beim Überschwappen Tropfenkranz über den Rand; klemmende Spülung = dauerndes leichtes Blubbern.
Laden & Start: `wwwroot/loader.js` (Ladebildschirm in index.html) lädt `js/scene.js` und `assets/toilet_room.glb` parallel zum .NET-Runtime-Boot (fetch mit `cache: "no-cache"`, also immer frisch) und zeigt echten Fortschritt: Bytes von Runtime (Blazor-Prozent × geschätzte 6,5 MB) + Bundle + Raum = 86 %, Rest = Szene vorbereiten (Parsen, dann Shader-Kompilierung als gedämpfte Schätzung bis `envReady`). Das Bundle wird aus den Bytes per Blob-URL importiert (Fallback: normaler Import), der Raum aus den Bytes geladen. Danach Startbildschirm „Spiel starten“ (Enter/Leertaste; nötig, damit der Browser Ton abspielt) und Intro (`intro` in interactions.de.json: Takte mit `delay`, `text`, `sfx`, `visual`): „So. Und nun wieder an die Arbeit.“ → Blick zur Tür (`watch` + `watch_stay`), Griff zweimal vergeblich gedrückt, Tür ruckt → „Hm? Die Tür geht nicht auf.“ Während des Intros keine Menüs. Test: `node tools/intro_shots.mjs <url> <ordner>`.
Türgriff: Runtime-Visual `handle` (Knoten, `handle_pivot` = Knoten auf der Drehachse, `handle_axis` Blender-Vektor, Standard x; `handle_deg` 38; `handle_tries`) drückt den Drücker um die Rosette runter und lässt ihn zurückfedern; an allen „Tür öffnen“-Aktionen, verschlossen zweimal mit kleinem Ruck der Tür.
Schrift: Rubik (variabel 300–900, SIL OFL) lokal in `wwwroot/fonts/rubik/` (nur Latin + Latin Extended, ~55 KB, Latin per `preload` in index.html), kein Google-Fonts-CDN (offline auf itch, keine Spielerdaten an Dritte). Logo: Quelle `art/logo.png` (1024², transparent), im Spiel `wwwroot/img/logo.webp` (640 px) auf Lade- und Startbildschirm; daraus `favicon.ico`/`favicon-32.png` (transparent), `apple-touch-icon.png` (180), `icon-192/512.png` und `icon-maskable-512.png` auf #0b0b0b, `manifest.webmanifest` (Vollbild, Querformat). Neu erzeugen per ffmpeg (scale lanczos, libwebp q88).
Textpanels (Dialog, Aktionsmenü): dunkles Band ohne Rahmen, links/rechts per `mask-image` ausgeblendet, dahinter `backdrop-filter: blur(7px)` (bewusst ohne `prefers-reduced-transparency`-Fallback: Windows meldet das bei ausgeschalteten Transparenzeffekten, der Blur soll trotzdem da sein).
Aktionsmenü: Objektname groß und fett, ✕ als fettes SVG. Das Menü zeigt nur Verben (Aktionen ohne `has`) als abgerundete Rechtecke (Ecken wie die Item-Slots), alle gleich breit nach dem längsten Verb (7,5–10,5 rem, längere brechen im Button um): Desktop eine Reihe, Handy (≤ 640 px) eine Liste untereinander, nie scrollend. Verb-Texte kurz und ohne Objektnamen (der steht als Titel drüber). Item-Aktionen laufen über „Benutzen mit“ (User-Entscheidung Variante A, keine Hervorhebung passender Items, alles ausprobierbar): Item-Reihe „Benutzen:“ im Menü oder Item in der Tasche antippen (hochgehoben, Hover zeigt „Item → Objekt“), dann Objekt; nochmal antippen/Esc/Rücktaste legt es weg. Passt das Item nicht, rotiert ein Satz aus `use_fail`; eigene Gags pro Kombination = Aktion mit `has` ohne Effekt. Daten geprüft: pro Objekt und Item ist nie mehr als eine Aktion gleichzeitig möglich. Keine Zahlen-Badges mehr – 1–9 funktionieren weiter und stehen mit allen Tasten im Hilfescreen „Steuerung“ im Pause-Menü.
- Story: Der Spieler hat **kein Spiegelbild** – bewusstes Story-Element (am Arbeitsplatz unsichtbar gemacht). Erster Klick auf den Spiegel löst den Kommentar aus.

## 11. Nächste Schritte

- [x] Konzept & Designprinzip
- [x] Raum-Mockup per Python-Script (headless), Vorschau-Renders aus den Standpunkten → `blender/`
- [x] Interaktiver Raum-Viewer (Blazor + Babylon.js) mit Standpunkten, Licht, Spiegel
- [ ] Assets sichten (Lizenz, Polycount, Passform), Auswahl übernehmen, WC-Form verfeinern
- [ ] Lichtstimmung (Neonröhre, kälter, unangenehmer), Gebrauchsspuren
- [ ] Engine-Entscheidung (Einsatzkontext klären: Download/App vs. Einbettung in Web-Plattform)
- [ ] Prototyp: Standpunkt-Kamera, Interaktion, eine komplette Kaskade (Spiegel), Wasserstand mit Tod

Edit 023 (überarbeitet): Becken-Bruchstücke fallen nur noch runter (kein Wegschleudern: kein Kontakt zum stehengebliebenen Beckenrest, fast kein Kipp-Impuls, wenig Rückprall), Seed 5. `Soap_SinkFall` fällt mit; neue Spieldaten-Regel `reactions` (when/if/set, unabhängig davon, was die Änderung ausgelöst hat): Bricht das Becken, während die Seife noch drauf liegt, wird `soap` zu `fell_with_sink` (vom Boden aufhebbar).

Edit 035: Pümpel-Gummi als hohle Halbkugel-Glocke mit Kragen (vorher geschlossenes Ellipsoid).

Edit 036: Risse um die Seife in der Wand wachsen bei jedem Ziehen (`SoapCrack_1`–`_9`, jede Stufe blendet die vorige aus; Stufe 0 = `SoapShot_Hole_Cracks` beim Einschlag), laufen Richtung der Putzfläche, die beim 10. Ziehen fällt. Kein rundes Loch / Putzring mehr; die Seife in der Wand ist jetzt so abgerundet wie auf dem Becken (Bevel-Modifier fehlte).

Edit 037: WC prozedural neu gebaut (Schüssel, Sitz, Deckel, Wasser): D-Form im Grundriss (gerade an der Wand, ovale Front), Korpus nach unten verjüngt, alle Kanten rund, Sitz mit ovalem Loch und gerundetem Querschnitt. Becken = altes Halbellipsoid (0,13 × 0,17 × 0,22 m), damit Wasserstand, Abfluss, Pümpel, Bürste und Knauf passen. Danach 022 (Abfluss, Wasserstandstabelle) und 024 (Deckelbruch) neu gelaufen.

Edit 038: Schmutziger Urinring (`PlungerRing`, Decal mit gepackter Textur) auf dem Boden unter dem Pümpel, sichtbar sobald er abgezogen ist.

Edit 039: Waschbecken prozedural neu gebaut: Innenform eckiger (Superellipse statt Ellipse, vorne stärker als an der Hahnseite), Höhenprofil des alten Beckens übernommen (Mitte und untere Wand unverändert, damit die Spiegelscherben weiter aufliegen), Innenkante mit Viertelkreis gerundet (12 mm, vorne wo der Rand schmal ist weniger). Seife (032) dafür leicht versetzt; 019 (Risse, Chunk) und 023 (Beckenbruch) danach neu gelaufen. Die Beckenrisse gehen jetzt von der Bruchkante der Absplitterung aus (zackiger Ring als Zentrum).

Edit 041: Seife ohne Schattierungskanten (Bevel mit Harden Normals, 4 Segmente) für `Soap`, `SoapShot_Soap`, `Soap_SinkFall`.

Edit 040 + `blender/scripts/cracks.py`: Risse zackig wie splitternde Keramik (gerade Teilstücke, scharfe Knicke, Abzweige an Knicken) statt organischer Random-Walk. Gemeinsamer Generator für 019 (Waschbecken, Boden), 021 (Fliesen-Einschläge), 036 (Putz um die Seife, längere Teilstücke, weniger Abzweige); 040 tauscht nur die Meshes von `SoapShot_Crack_*` aus, damit 021 nicht neu laufen muss. 019 wertet den Aufprall jetzt mit stummgeschalteter `SinkBreak`-Spur aus (war von 023 abhängig) und meidet Treffer unter der Seife.

Ende in zwei Screens: zuerst Ergebnis (Tür offen / Ertrunken) mit „Weiter“ (JSON `next`), dann Hausmeister-Protokoll mit „Nochmal“.

Icons: Belichtung reduziert (Weltverlauf, Lichter, Exposure −0,6), Münze dreht die Fläche aus der Spiegelung des Hauptlichts.

Edit 044: Items sind dort zu sehen, wo sie benutzt werden. Dauerhaft (Zustands-Visuals): `Door_HolderMounted` (square_spindle `holder_on`, Halterstück wird dabei aus dem Inventar genommen), `Door_HairTie` (`wrapped`), `Toilet_StuffedPaper`/`_StuffedTowels` (neuer Zustand `toilet_stuffed`, freigestochert = `none`). Kurz (`Use_*`, neues Visual `flash` / `flash_move` / `flash_seconds`: Item gleitet herein, stochert, gleitet zurück, verschwindet): Bürste/Pümpel/Federstange im Lüftungsschacht, Münze/Scherbe an der Schraube, Seife unterm Hahn (SoapShot 1,5 s verzögert), Seife/Federstange am Vierkant, alle Keil-Versuche unter der Tür, Tasse über dem Klo. Neues Visual `rattle` (+ `rattle_move`, `rattle_delay`): Tür ruckt gegen den Keil (Aufschließen, „Tür öffnen“ mit Keil); Texte sagen jetzt klar „aufgeschlossen, aber unten klemmt von außen etwas“.

Edit 045: Papierkugeln im Mülleimer schneiden die Tasse nicht mehr (BVH-Überlappung, schrittweise weggeschoben).

Audio: `Scene/src/audio.ts`, Slots in `wwwroot/audio/audio.json`, stumme Platzhalter in `wwwroot/audio/{ambient,sfx}/<slot>.mp3`, Liste mit Beschreibungen in `SOUNDS.md`. Zwei Busse (Umgebung, Effekte), im Browser gespeichert; Pause-Menü dämpft die Umgebung. Auslöser: `sfx` an Aktionen und Visuals, `ambient` an Visuals, `ambient_start` in interactions.json; automatisch: Schritte/Waten, Spülung (je Modus), Spülknopf, Pümpel-/Bürstenstöße, Blasen, Wasserberührung, Tür-Ruckeln, Licht an/aus, UI.

Einstellungen / Sprache: Zahnrad oben rechts oder Esc (Rücksprung jetzt Backspace / Button) → Pause-Menü mit Sprache (DE/EN/FR), Lautstärke Umgebung/Effekte, Weiterspielen, Neu starten (mit Rückfrage). `LanguageService`: UI-Texte `wwwroot/i18n/{lang}.json`; Spielinhalte bleiben deutsch in den Datendateien und werden zeilenweise über `wwwroot/i18n/content.{lang}.json` (deutsche Zeile → Übersetzung) übersetzt, leer = Deutsch. Nach Textänderungen `python src/ToiletEscape.Web/tools/i18n_extract.py` (neue Zeilen kommen leer dazu, Übersetzungen bleiben).

Edit 046: Die nicht nehmbare Hälfte des Klorollenhalters (`PaperHolder_FallenRest`) bleibt an der Wand montiert statt am Boden zu liegen; Aktion „Abreißen“ scheitert mit Text. Klorolle beim Ansehen: Ärger über falsch herum aufgehängtes Papier (beide Varianten), kein „klemmt“ mehr.

Nasse Hände (`Scene/src/wetHands.ts`): Nach Wasserkontakt (Klick ins Wasser oder in die Schüssel, Hände waschen, Seife nass machen, Schöpfen; Visual `wet`: clean/room/toilet) hinterlässt jede UI-Berührung 1–3 fast klare Tropfen (DOM-Overlay, Verlauf + Innenschatten + `backdrop-filter`). Sie sitzen auf dem berührten Panel (Menü, Dialog, Pause-Menü, Steuerkreuz …), laufen wie Regen an der Scheibe ruckweise darüber nach unten, lassen kleine Tröpfchen zurück, tropfen an der Unterkante nach kurzem Sammeln ab und verschwinden, die kleinen verdunsten; Beim Antippen spritzt ein Kranz kleiner Tröpfchen weg, der Haupttropfen landet platt und wackelt rund, bevor er losläuft; schließt das Panel (Aktion gewählt), bleiben die Tropfen an ihrer Bildschirmstelle und laufen dort weiter. Trocknet über ~75 s und mit jeder Berührung; braunes Klowasser gibt braune Tropfen. Einmaliger Kommentar `wet_ui`, Sound-Slot `ui_wet_touch`.

Fokus (Hover / Auswahl): oranger Außenglow, additiv, langsam atmend (1,8 s, 55–100 %). Eigener Pass: nur die fokussierten Meshes als weiße Maske (volle Auflösung, 4× MSAA) in eine Render-Target-Textur, weichgezeichnet (7 px, schneller Abfall, gedeckelt gegen Aufsummieren bei vielen Splittern), nur außerhalb der Silhouette aufs fertige Bild addiert. Davorliegende Objekte (Papier im WC) bekommen keinen Rand.
Bodenwasser (Edit 048): trübes Graubraun (0,13/0,12/0,085, Alpha 0,6) statt milchig hellblau; Spritzer und nasse Finger nehmen die Farbe der berührten Wasserfläche an.
Lüftungsschacht (Edit 047): echtes Loch in der Deckenplatte, `Vent_Hole` ist ein Schacht (0,25 m, Wände nach oben dunkler, schwarzer Deckel). Keine HighlightLayer (braucht Stencil, den das MSAA-Pipeline-Target nicht hat) und kein `renderOutline` (mit SSAO schwarz).
Klopapierhalter (Edit 049): eigenes gebürstetes Metall `M_HolderMetal` (0,5, Rauheit 0,32) statt `M_Chrome`, glänzt nicht mehr wie die Spiegelscherben.
Interaktive Objekte haben eigene Mesh-Daten (Edit 050): geteilte Meshes werden in Babylon zu `InstancedMesh`, die der Fokus nicht erfasst (Federstange am Boden, Seife).
Büroklammer an der Spültaste (Edit 051, baut über 043 mit `EYES` neu): Augen nebeneinander quer zur Klammer.
Lampenrisse (Edit 052): glasartig, gerade Radialrisse mit harten Knicken, spitze Abzweige, eckige Ringrisse.
Fokus bei kaputtem Deckel: der intakte `Toilet_Lid` füllt als Masken-Kopie (eigener Layer) das Loch. Raumhülle (Wände, Boden, Decke) verdeckt in der Maske; bei Wasser verdecken alle Objekte.
Pümpel: jeder Stoß spritzt Tropfen über den ganzen Bildschirm (`wet.screenSplash`, Wasserfarbe des WCs, laufen am unteren Rand ab, danach sind die Finger nass). Blasen im WC (entstehen beim Spülen, v. a. verstopft): StandardMaterial, Alpha 0,14, scharfes Glanzlicht (`useSpecularOverAlpha`); Fresnel-Rand füllte sich bei den kleinen Instanzen weiß.
Freies Spülen (6 s): Strudel im Wasser-Shader (`vortexH`: Trichter über dem Abfluss + drehende Spiralarme, Normalen per Differenzen), der Spiegel sinkt bis 0,245 m und schrumpft mit dem gemessenen Schüsselquerschnitt (`BOWL_R`), letzter Schlürfer, dann läuft die Schüssel wieder voll.
Aktions-Steps: `"steps": [{ "label": "", "at_line": n, "set"/"do"/"target"/"sfx"/"visual" }]` laufen erst, wenn die Dialogseite mit Zeile n erscheint (Zeile n beginnt immer eine neue Seite); wird der Dialog vorher geschlossen, laufen sie trotzdem. Genutzt beim Bürsten-Angeln im Schacht: Lampe knackt auf Seite 2, Deckel bricht und Sprung nach unten auf Seite 3.
Test-Hooks (nur Debug-Build): `__toilet.dotnet("DebugSetup", states, items, viewpoint)` und `__toilet.dotnet("DebugState")`.
Lüftungsschrauben (Edits 053/054): Schlitz, Köpfe 12 mm, dunkler Schlitzstreifen `Vent_ScrewSlot*`. Fingernagel-Gag (abgepult) beim Gitter: Ansehen und neue Aktion „Mit den Fingern aufschrauben“.
Lüftungsschacht sauber (Edit 055): eine Wandfarbe, Wände 1 mm innen ab Deckenunterkante (kein Absatz, kein Z-Fighting mit der Schnittkante).
`flash_turn` / `flash_turn_from` / `flash_axis`: ein benutztes Item dreht sich um seine Mitte statt zu stochern (Münze und Scherbe im Schraubenschlitz, 80° hin und her, ausgerichtet auf den Schlitzwinkel 20°).
Fliesenbruch (Edit 057, `cracks.TileBreak`, abgeleitet aus Referenzfotos): wenige lange, leicht gebogene Risse vom Einschlag bis zur Fliesenkante; die Fuge stoppt sie (Neustart in der Nachbarfliese versetzt und mit neuer Richtung); Risse enden an Kanten oder an anderen Rissen (T-Stoß), nicht mitten in der Fliese; einige Querrisse; breit und abgeplatzt am Einschlag, außen haarfein. Gilt für Floor_Cracks, SoapShot_Crack_* und die Lampe (Paneel als eine Fliese). Lampenrisse und Loch sind gedämpft leuchtend (M_LampCrack, Runtime: Paneel-Emission × LAMP_CRACK_GLOW 0.35), die schwarzen LampBreak_Chip_* sind entfernt.
Wasserstrahl (stream.ts): Faucet_Water wird zur Laufzeit ein starrer, gerader Stab (keine Bewegung), der bis zum ersten Hindernis fällt; am Aufprall dichte Ringe (drop alle 0,07 s, plop alle 0,45 s) und viel Spritzer (Raycast: Becken, Scherben im Becken, Siphon, Bodenwasser, Boden); am Aufprall feine längliche Spritzer (splash(..., blobs=false), Tropfen enden im Becken über `floor`), auf Wasser zusätzlich Ringe. Kaputtes Becken + Hahn auf: zweiter, breiter Strahl Sink_Overflow fällt an der Bruchkante neben dem Abfluss zu Boden.
Beckenwasser eigenes Material M_SinkWater (graublau, Edit 060). Putzrisse um die Seife im TileBreak-Stil, hellgrau M_PlasterCrack, wachsen weiter pro Zug (Edit 061). Ziegel hinter dem Putz werfen keine Schatten (Streifen/Akne auf Wall_South_Stripped). M_HolderMetal im Runtime matter (Rauheit 0.5, Env 0.45).
Putzrisse um die Seife starten in der Mitte unter der Seife (kein Spalt am Seifenrand), Wachstum ab dem Seifenrand gezählt (061). Ziegelrisse PlasterFall_BrickCracks nach dem Putzabfall, auf die Ziegelflächen projiziert, an Fugen unterbrochen (062). Putzbrocken am Boden: Interactable plaster_rubble statt brick_wall (063; 030 würde das bei erneutem Lauf zurücksetzen).
Zerstörungsstatistik: `damage` in interactions.de.json (Liste von if-Blöcken, gleich gewichtet, Bedingung "a|b" = eine davon), eine Zeile im Hausmeister-Protokoll: „Betriebsfrieden des stillen Örtchens: zu N % zerstört.“ Debug: `DebugEnding(gameOver, report)`.
Kaputte Lampe (Edit 058/059, main.ts): Paneel hängt an der unteren Ostkante (Origin = Scharnier), kippt 4° nur nach unten statt halb in die Decke; Lampenrisse 6 mm vom Rand. Der Treffer schaltet das Licht in ~0,1 s um (kein Fade, kein Flackern). Spiegelungen (Umgebungs-Probe, einmal bei weißem Licht aufgenommen) werden per reflectionColor in der gesättigten Lampenfarbe getönt, das Glanzlicht der Deckenlampe folgt ihrer Farbe. Waschbecken-Risse haben eigenes Material M_SinkCrack (graubraun statt schwarz).
Boden- und Lampenrisse im Stil der Waschbecken-Risse (Edit 056): wenige lange, kräftige Risse (4 mm / 3,4 mm), selten verzweigt, 1,5 mm über den Fliesen (vorher fein verästelt und gestrichelt durch Z-Fighting).
Neue Visual-Felder immer auch in `VisualSpec` (Interactions.cs) eintragen, sonst verwirft C# sie beim Laden der Aktionen.
Büroklammer-Icon: aufrecht, Augen nebeneinander wie in der Szene.
Seifen-Icon: eigenes, satteres Grün nur fürs Icon (`recolored` in render_icons.py).
Trübes WC-Wasser: Blasen werden erst in den letzten ~12 mm unter der Oberfläche sichtbar und nehmen die Wasserfarbe an; Spritzer ebenso.

Münze (Edit 064, `blender/scripts/coin.py`): echte 50-Cent-Geometrie – geriffelter Rand, erhabener Randstab auf beiden Seiten, vertieftes Feld, geprägte „50“ und „EURO CENT“; gleiches Modell für `Coin_50ct` und das Inventar-Icon. Pümpel-Icon: Stiel achsgerade auf der Glocke (in der Szene lehnt er 9° schräg an der Wand).
Verschmierter Schacht (Edit 065): `VentMuck_*` (Bürstenstriche mit Borstenschlieren, Kleckse, hängende Tropfen an der Unterkante, Material M_VentMuck), sichtbar ab `vent_dirt: smeared` – gesetzt beim Angeln mit der Klobürste; Protokoll- und Schadenszeile.
Feuer (`Scene/src/fire.ts`, Visual `fire: {name: [bx, by, bz, level, size, lx, ly, lz]}`): Flammen = 2 Y-Billboards mit prozeduralem Shader (fbm-Turbulenz, Hitze→Farbrampe, additiv) + Halo-Quad; Rauch ~70 weiche Partikel, ein paar Funken; ein warmes Punktlicht ohne Schatten, Helligkeit folgt nur dem Level (kein Flackern), sitzt zur Raummitte versetzt (sonst weiße Hotspots an den nahen Wänden). Level 0 = aus, ~0,25 = Glut, 1 = brennt.
Ein Feuer mit `size` < 1 leuchtet mit size² (kleines Papierfeuer an der Steckdose ohne Hotspot).
Mülleimer & Feuer (Edit 066): Aschenbecher mit Kippen auf der Vorwand-Ablage, Feuerzeug darin (Item). „Durchsuchen“ holt nur einen Teil raus, Restpapier bleibt (`bin_fuel: paper`) und ist direkt anzündbar. Papierhandtücher sind unendlich (kein `take`). Brennt `bin_fire` → Ruß an den Ecken, Eimer angekohlt; nach 75 s Glut, nach 50 s aus; Deckel zu, Tasse oder Flutwasser (`bin_flooded`, ab 0,3 m) löscht. Rauch macht den Raum dunstig (Szenen-Nebel EXP2, baut sich auf, bleibt).
Timer (`timers` in interactions.de.json, `Home.razor` StepTimers): Bedingung `if`, Wartezeit `after`, dann Effekte/Visual/Text; neu gestartet, wenn ein Zustand aus `if` neu gesetzt wird.
Strom & Steckdose (Edit 067): Steckdose an der Ostwand neben dem Waschbecken (y 0,8, z 1,1). Büroklammer rein → PENG (Funken, Kamera-Ruck), Stromausfall mit dem zweiten Textsatz (`steps` at_line 1: `power: off`, Visual `power` 0, Licht und Medusa-LEDs aus), Brandfleck mit weicher Rußfahne. Papier vorher reinstopfen → brennt 5 s, fällt ins Becken. Flut erreicht die Steckdose (1,06 m) → Zischen, bläuliche Unterwasser-Funken, FI fällt, dunkel; kein Game Over (User-Entscheidung). „Ansehen“ dreht die Kamera per `watch` zur Steckdose (Look-Aktionen wenden ihr Visual nach dem Standpunktwechsel an).
Deckenleuchte Stufe 2 (Edit 068): LED-Panel statt Röhre. Erneut antippen oder mit Bürsten-/Pümpelstiel anstoßen → Abdeckung zerspringt (16 Scherben, Track `LampShatter`), aus dem Loch hängt „Medusa“: 13 bunte Kabel mit G4-LED-Stäbchen, LED-Platine mit Kühlkörper, Treiberbox; pendelt leicht (`sway`), Licht hängt tiefer (`lamp`[5] = drop).
Ausgebrannter Eimer (Edit 069): `TrashFire_Char` = hellgraues Aschebett (13 cm über dem Boden) mit eingerollten schwarzen Papierfetzen statt der Papierkugeln; `TrashFire_Soot_Inside` = Ruß innen an der Eimerwand (Alpha-Verlauf, oben ausgefranst), erscheint mit dem Feuer. Das Papier verkohlt beim Brennen (Tint). Außen bleibt der Stahleimer unverändert (Tint auf Metall wirkte wie schwarzes Chrom).

Tretpedal-Mechanik (Edit 070): `TrashBin_PedalHinge` = Halteblech mit zwei Laschen und Bolzen am Eimerfuß plus dunkler Hebelschlitz in der Eimerwand; `TrashBin_Pedal` mit Trittrillen, zwei Armen um den Bolzen und Hebelzunge im Schlitz. Abgebrochen: `TrashBin_PedalStub` (ein Arm hängt verbogen am Bolzen, Schlitz leer) und `TrashBin_PedalBroken` liegt direkt vor dem Eimer. Eimerdeckel (Edit 071): hohle Kappe mit gerolltem Rand und Schürze über dem Eimerrand. Klorollenhalter (Edit 072): Arme dicker/länger, Stange dünner, ihre Enden stecken in den Armen. Feuerzeug (Edit 073) liegt flach neben dem Aschenbecher statt quer über den Kippen.

Flammen: zur Kamera gedrehte Quads (Hochachse = projizierte Senkrechte, von oben verkürzt), additiv; im Eimer werden die Quad-Ecken in den Eimerzylinder gezogen (Feuer-Spec Werte 9–12), damit nichts durch die Wand sticht und die Spitzen erhalten bleiben. Der Spiegel zeigt das Feuer (Render-Liste per Prädikat, Quads für den Spiegel-Pass zur gespiegelten Kamera gedreht).

Löschen mit der Tasse: Zustand `cup_water` (empty/full). „Tasse füllen“ am laufenden Wasserhahn oder im offenen Klo (nicht bei Hochwasser – dann wird geschöpft). „Löschen“ am Eimer nur mit voller Tasse, danach leer.
Feuer-Optik: Flipbook. `blender/scripts/fire_flipbook.py` simuliert ein 2D-Feuer (Stable Fluids: Auftrieb, Vorticity Confinement, Brennstoff in Puffs über ein klumpiges Papierbett) und packt 32 Frames als Loop in `wwwroot/img/fx/fire.png` (R = Hitze, G = Glow; Vorschau in `blender/export/fire_flipbook/preview.png`). Fünf Quads um das Papier spielen es mit eigenem Tempo, Startframe und gespiegelt; der Shader blendet zwei Frames und schneidet scharfe Farbbänder (Rand rot, orange, gelb, Kern) heraus, additiv. Nach neuem Atlas `?v=` in `ATLAS_URL` (fire.ts) hochzählen. Mantaflow wurde verworfen: aufintegriert gab es flache, streifige Feuer. Licht: sitzt auf Randhöhe über dem Brennbett (Spec-Offset 0,04/0,04/0,17), folgt einem eigenen, nachlaufenden Pegel (Level^1,6, steigt max. 0,55/s): kein Licht, bevor Flammen über den Rand ragen; sanfte Unruhe (±8 %, 1–2 cm Drift). Glow + Shine: runde, zur Kamera gedrehte Quads tief im Eimer (mit Tiefentest). Rauch: (1) Rauchsäule = eigener Flipbook-Quad (`fire_smoke.png`, zweite Simulation im selben Skript mit eigenem Zufallsgenerator; Soft-Particle-Fade gegen die Szenentiefe aus `enableDepthRenderer`, im Spiegel-Pass aus), (2) Raumnebel = große, sehr transparente Partikel (Babylon-Size-Gradienten sind absolute Meter, 0,5→4,5 m) plus Szenen-Nebel.
Keine Ruckler mitten im Spiel: Neue Lichter, Nebel oder erstmals sichtbare Materialien kompilieren alle Shader neu (Schwarzbild/Flackern). Deshalb: ein gemeinsames Feuerlicht, das von Anfang an existiert (Stärke 0); Flurlicht bleibt immer aktiviert; Nebel EXP2 ab Start mit Dichte 0; Feuer werden beim Laden mit Level 0 angelegt; `warmup` (nach den Start-Visuals, hinter dem Ladebildschirm) klont alle Tint-Materialien (`InteractionBook.TintTargets`) und rendert alle versteckten Meshes 4 Frames lang. Prüfen mit Frame-Zeiten (requestAnimationFrame) statt nur Screenshots.
Deckenleuchte ohne Klodeckel: vom Boden aus mit Bürsten-/Pümpelstiel anstoßen oder das Haargummi dagegen schnipsen (fällt zurück, bleibt im Inventar).
Startbildschirm & Intro: großes Logo (schwingt am Nagel, ±2,2°), darunter „Spiel starten“ als schlichter weißer Text. Intro als Cutscene: schwarze Balken oben/unten, kein Steuerkreuz, langsame Kameradrehung zur Tür (`watch_seconds` 2,4); endet, wenn die letzte Zeile weggeklickt ist. „Skip »“ unten rechts im Balken (auch Esc): keine weiteren Zeilen/Sounds, nur noch eine schnelle Kameradrehung (0,7 s) zur Endposition, dann der normale Ausklang.
Flut & Spülen: Steht die Flut über dem WC-Rand (`toilet_submerged`), zeigt Spülen keine Wirkung in der Schüssel. Ist der Abfluss frei, sinkt der Raum während der Spülung um 3,5 cm in 6 s (Rattenklappe öffnet nur beim Spülen), klemmende Spülung lässt dauerhaft langsam ablaufen; verstopft passiert nichts.
