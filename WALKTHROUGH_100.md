# Walkthrough: 100 % Zerstörung

Ziel: „Betriebsfrieden des stillen Örtchens: zu 100 % zerstört.“ Gezählt wird der Zustand am Ende (Tür auf oder abgesoffen), 17 Schäden, alle gleich viel wert (Liste: `damage` in `wwwroot/data/interactions.de.json`).

Abgeleitet aus den Spieldaten, noch nicht am Stück durchgespielt.

## Die Fallstricke

- **Waschbecken verstopfen geht nur, solange es nicht abgebrochen ist.** Also zuerst verstopfen, dann zerstören.
- **Das Waschbecken bricht nur ganz ab, wenn es schon wackelt**, während der Spiegel herunterfällt. Wackeln kommt vom Klopapier-Abreißen.
- **Das Klo stopfen geht nur, wenn der Abfluss frei ist**, und frei wird er erst, nachdem der Drehknauf heraus ist (Pümpel) und mit der Bürste gestochert wurde.
- **Klopapier und Papierhandtücher werden verbraucht:** eins für das Waschbecken, das andere für das Klo.
- **Die Überschwemmung zählt nur, wenn das Wasser am Ende noch steht.** Deshalb kommt sie zuletzt.

## Reihenfolge

| # | Wo / womit | Aktion | Schaden |
|---|---|---|---|
| 1 | Klopapierhalter | Klopapier abreißen | Halter halb aus der Wand, Waschbecken wackelt |
| 2 | Waschbecken | Seife nehmen (sonst fällt sie später mit dem Becken – vom Boden aufheben geht aber auch) | – |
| 3 | Waschbecken + Klopapier | Abfluss mit Klopapier verstopfen | Waschbecken verstopft |
| 4 | Pümpel | Zweimal ziehen | Spiegel fällt: Spiegel zerbrochen, Waschbecken bricht ab (deckt alle drei Waschbecken-Stufen ab), Bodenfliese gesprungen. Münze liegt frei |
| 5 | Boden | Münze und Spiegelscherbe aufheben | – |
| 6 | Mülleimer | Pedal treten | Pedal abgebrochen |
| 7 | Mülleimer | Deckel öffnen, durchsuchen | Papierhandtücher, Haargummi, Tasse … |
| 8 | Klo (Deckel auf) + Pümpel | Pümpeln | Pümpel bricht: Stiel ab. Drehknauf und Stielsplitter im Inventar |
| 9 | Klobürste | Zweimal nehmen | – |
| 10 | Klodeckel zu, draufsteigen | Lüftungsgitter mit Münze (oder Scherbe) aufschrauben | Gitter abgeschraubt |
| 11 | Auf dem Deckel + Klobürste | Im Schacht angeln, Dialog durchklicken | Büroklammer gefunden, Deckenleuchte kaputt, Klodeckel zerbrochen |
| 12 | Klo + Klobürste | Stochern, bis der Abfluss frei ist | – |
| 13 | Klo + Papierhandtücher | Hineinstopfen | WC verstopft |
| 14 | Wasserhahn | Aufdrehen, Seife nass machen | Seife schießt in die Wand: Fliesen gesprungen |
| 15 | Seife in der Wand | Zehnmal rausziehen | Putz fällt ab |
| 16 | Spülung + Büroklammer | Spülknopf festklemmen | Spülung blockiert, Klo läuft über. Hahn offen lassen: das kaputte Becken flutet mit |
| 17 | Warten | Wasser steigt | Überschwemmung |

## Ende

- **Variante A, Tür:** Drehknauf auf den Vierkant stecken und drehen, Keil mit dem Stielsplitter wegschieben, Tür öffnen, solange das Wasser noch steht.
- **Variante B, abgesoffen:** Einfach weiter warten. Auch das Game-Over-Protokoll zeigt die Prozentzeile, und das Wasser steht garantiert.

Schritt 14 bis 15 vor Schritt 16 erledigen: Das Seifenziehen dauert, und ab dem Festklemmen steigt das Wasser.

## Offene Punkte zum Testen

- Ab welchem Pegel „Überschwemmung“ zählt (room_water = deep): vor dem Türöffnen sicherheitshalber knietief warten. Die Tür selbst lässt laut Daten nichts ablaufen.
- Ob „Seife nass machen“ am abgebrochenen Waschbecken angeboten wird (laut Daten ja: nur der Hahn muss laufen).
