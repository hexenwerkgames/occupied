# Soundliste – Out of Order

Alle Sounds sind Slots in `src/ToiletEscape.Web/wwwroot/audio/audio.json`. Jeder Slot hat eine stumme Platzhalter-Datei
(`wwwroot/audio/ambient/<slot>.mp3` bzw. `wwwroot/audio/sfx/<slot>.mp3`). Zum Einbauen die Datei gleichen Namens überschreiben
(MP3, 44,1 kHz; Mono reicht für SFX) – oder in `audio.json` `src` auf eine andere Datei setzen. Mehrere Varianten:
`"src": ["sfx/bubble_pop_1.mp3", "sfx/bubble_pop_2.mp3"]`. Lautstärke pro Slot: `volume`. Browser-Reload genügt.

Zwei Lautstärkeregler (Settings): **Ambient** (alle Loops, inkl. Radiomusik) und **Effekte** (Raum-Interaktionen + UI).

## Ambient (Loops, Bus „Ambient“)

| Slot | Wann | Beschreibung / Suchhinweis |
|---|---|---|
| `room_tone` | ganzes Spiel | Raumton: Lüftungsrauschen + leises Brummen der Neonröhre, kleiner gefliester Raum. Nahtlos loopbar, 30-60 s. |
| `corridor_office` | Start bis Tür aufgeschlossen | Büro hinter geschlossener Tür, dumpf: Stimmen, Tippen, Telefon, ab und zu Lachen der Kollegen. Loop 60 s+. |
| `corridor_radio` | Start bis Tür aufgeschlossen | Radiomusik von draußen, stark gedämpft (Tiefpass, durch Tür). Loop 1-3 min, lizenzfrei. |
| `corridor_empty` | nach dem Aufschließen (Kollegen weg) | Leeres Bürogebäude nach Feierabend: fast still, ferner Kühlschrank/Kopierer im Standby, Lüftung. |
| `vent_draft` | Lüftungsgitter offen | Luftzug/Rauschen aus offenem Lüftungsschacht, etwas hohl. |
| `lamp_buzz` | Deckenlampe beschädigt | Defekte Leuchte: sirrendes Summen, gleichmäßig (kein Knistern im Takt, kein Flackern). |
| `faucet_running` | Wasserhahn auf | Wasserhahn läuft voll ins Waschbecken. Loop. |
| `flush_running` | Spülung festgeklemmt | Dauerspülung: Wasser rauscht ununterbrochen in die Schüssel. Loop. |
| `flood` | Boden steht unter Wasser | Leises Plätschern/Glucksen von stehendem Wasser im Raum, vereinzelte Tropfen. |
| `fire_crackle` | Feuer im Mülleimer (Glut: leiser) | Brennendes Papier in einem Metalleimer: Knistern, leises Fauchen. Gleichmäßig, Loop. |

## Effekte – Spieler & Wasser

| Slot | Wann | Beschreibung / Suchhinweis |
|---|---|---|
| `step` | Viewpoint wechseln (trocken) | Zwei, drei Schritte auf Fliesen, Straßenschuhe. |
| `step_wade` | Viewpoint wechseln (Wasser) | Schritte durch knöcheltiefes Wasser. |
| `lie_down` | Durch den Türspalt schauen | Hinknien/auf die Fliesen legen, Stoffrascheln. |
| `climb_up` | Auf Klodeckel steigen | Auf Klodeckel steigen: Plastik knarzt unter Gewicht. |
| `water_touch` | Ins Wasser greifen/klicken | Hand ins Wasser, kleines Platschen. |
| `water_bail` | Mit Tasse schöpfen | Tasse schöpft Wasser, gießt ins Klo (mehrmals). |

## Effekte – Tür

| Slot | Wann | Beschreibung / Suchhinweis |
|---|---|---|
| `door_knock` | Klopfen | Knöchel auf Holztür, 3x. |
| `door_handle` | Tür öffnen (Klinke) | Türklinke runter, Falle klickt, Tür bewegt sich nicht. |
| `door_rattle` | Tür ruckt gegen den Keil | Tür wird gedrückt und ruckelt in der Zarge, dumpfer Anschlag unten. |
| `door_unlock` | Riegel aufgeschlossen | Klack eines Bad-/WC-Riegels. |
| `door_open` | Tür geht auf (Ende) | Tür schwingt auf, Scharnier. |
| `colleagues_leave` | nach dem Aufschließen | Draußen: Lachen verstummt, Radio aus, Schritte entfernen sich, Lichtschalter klickt. |
| `knob_mount` | Drehknauf aufstecken | Metallknauf auf Vierkant schieben, Drehen. |
| `knob_turn` | Riegel drehen | Kleiner Drehknauf dreht, Klick. |
| `holder_press` | Halterstück aufpressen | Metallrohr wird auf Vierkant gepresst, knirscht, dann Kurbeldrehen. |
| `spindle_squeak` | Federstange drehen | Gummi quietscht auf Metall, rutscht durch. |
| `hair_tie_wrap` | Haargummi wickeln | Gummiband dehnen und schnappen lassen, mehrmals. |
| `soap_rub` | Halterstück einseifen | Trockene Seife reibt an Metall, kratzig. |
| `wedge_poke` | Am Keil stochern | Stab stochert unter der Tür, Holz auf Fliese. |
| `wedge_slide_away` | Keil weggeschoben | Holzkeil kippt und schlittert über Fliesen in den Flur. |

## Effekte – Toilette

| Slot | Wann | Beschreibung / Suchhinweis |
|---|---|---|
| `lid_open` | Klodeckel auf | WC-Deckel hochklappen, Plastik. |
| `lid_close` | Klodeckel zu | WC-Deckel zuklappen, Plastik-Klappern. |
| `lid_break` | Klodeckel bricht | Plastik-WC-Deckel bricht, Splittern + Aufprall. |
| `flush_button` | Spülknopf drücken | Drückerplatte klickt. |
| `flush_free` | Spülen (frei) | Normale WC-Spülung mit Nachlaufen. |
| `flush_clogged` | Spülen (verstopft) | Spülung, Wasser steigt gurgelnd, glucksen, kein Abfluss. |
| `flush_full` | Spülen (randvoll) | Spülung bei vollem Becken: schwappt über, platscht auf den Boden. |
| `bubble_pop` | Blasen in der Schüssel | Kurzer Blub einer Luftblase. Gern mehrere Varianten als Liste. |
| `plunger_plunge` | Pümpeln (je Stoß) | Saugglocke drückt ins Wasser, schmatzt. |
| `plunger_pull_out` | Pümpel rausziehen | Saugglocke löst sich mit lautem Plopp. |
| `brush_stir` | Mit Bürste stochern (je Stoß) | Klobürste rührt in Wasser, kratzt am Keramikboden. |
| `paper_stuff` | Papier hineinstopfen | Papier zerknüllen und in Wasser drücken. |
| `clip_jam` | Büroklammer festklemmen | Kleines Metallklicken, Knopf bleibt unten. |
| `clip_pull` | Büroklammer rausziehen | Büroklammer rausziehen, Knopf schnappt zurück. |

## Effekte – Waschbecken, Seife, Wand

| Slot | Wann | Beschreibung / Suchhinweis |
|---|---|---|
| `faucet_on` | Wasserhahn auf | Hebel/Griff drehen, Wasser setzt ein. |
| `faucet_off` | Wasserhahn zu | Hahn zu, letzter Tropfen. |
| `hands_wash` | Hände waschen | Hände unter Wasserstrahl reiben. |
| `soap_squish` | Seife nass machen | Seife unter Wasser, glitschig, schmatzend. |
| `soap_ricochet` | Seife fliegt (Querschläger) | Mehrere harte Aufschläge (Fliese, Wand, Boden), endet mit dumpfem Einschlag in Putz. |
| `soap_drop` | Seife fällt mit dem Becken | Seifenstück fällt auf Fliesen. |
| `soap_pull` | Seife aus der Wand ziehen | Ruckeln an etwas Festsitzendem, Putz knirscht. |
| `plaster_crack` | Putz reißt weiter | Putz/Fliese knackt, kleine Brocken rieseln. |
| `plaster_fall` | Putz fällt großflächig | Großflächig fallender Putz und Fliesen, Staub, Geröll. |
| `brick_knock` | Gegen Ziegel klopfen | Knöchel auf Ziegelstein, dumpf. |
| `sink_crack` | Waschbecken bekommt Risse | Keramik knackt. |
| `sink_break` | Waschbecken bricht ab | Keramikbecken bricht, fällt und zerschellt auf Fliesen. |
| `sink_chunk_scrape` | Bruchstück dranhalten | Keramikscherbe schabt an Keramik. |
| `sink_unclog` | Abfluss freimachen | Nasses Papier rausziehen, Wasser gurgelt ab. |
| `mirror_straighten` | Spiegel gerade rücken | Spiegel rutscht an der Wand, Rahmen schabt. |
| `mirror_crash` | Spiegel fällt | Spiegel fällt und zerspringt. |
| `tile_crack` | Bodenfliese springt | Bodenfliese knackt. |

## Effekte – Gegenstände, Mülleimer, Lüftung, Licht

| Slot | Wann | Beschreibung / Suchhinweis |
|---|---|---|
| `pickup` | Gegenstand nehmen | Kurzes Aufnehmen, Stoff/Hand. |
| `coin_pickup` | Münze aufheben | Münze von Fliese aufheben, Klimpern. |
| `shard_pickup` | Scherbe aufheben | Glasscherbe aufnehmen, leises Klirren. |
| `paper_tear` | Klopapier abreißen | Klopapier abrollen und abreißen. |
| `holder_rip_off` | Papierhalter reißt ab | Metallhalter reißt aus Dübeln, Putz bröckelt. |
| `rod_clatter` | Federstange fällt | Metallstange klappert auf Fliesen. |
| `plunger_tug` | Am Pümpel ziehen | Saugglocke klebt, Gummi quietscht. |
| `plunger_rip` | Pümpel losgerissen | Saugglocke reißt mit lautem Schmatzen ab. |
| `plunger_break` | Pümpelstiel bricht | Holzstiel bricht/splittert. |
| `bin_pedal` | Pedal treten | Tretpedal Mülleimer, Metall. |
| `pedal_break` | Pedal bricht ab | Metall-/Plastikpedal bricht ab, schlittert. |
| `bin_lid_open` | Mülleimer auf | Mülleimerdeckel klappt auf. |
| `bin_lid_close` | Mülleimer zu | Mülleimerdeckel klappt zu. |
| `bin_rummage` | Mülleimer durchsuchen | In Papiermüll wühlen. |
| `screw_turn` | Schrauben lösen | Schraube mit Münze herausdrehen, mehrere. |
| `vent_grille_drop` | Lüftungsgitter klappt runter | Blechgitter fällt/klappt runter, Staub. |
| `vent_reach` | In den Schacht greifen | Hand im Blechschacht, Schaben. |
| `vent_poke` | Im Schacht angeln | Stiel stochert in Blechschacht, hohles Klappern. |
| `lamp_tap` | Gegen Lampe tippen | Finger tippt gegen Plastikabdeckung. |
| `lamp_crack` | Lampe getroffen | Stiel trifft Leuchte: Knack, Plastik, kurzes Sirren. |
| `light_off` | Licht geht aus (Bewegungsmelder) | Relais-Klick, Neonröhre aus. |
| `light_on` | Licht geht an | Relais-Klick, Neonröhre startet (ohne Flackern). |

## Effekte – Feuer & Strom

| Slot | Wann | Beschreibung / Suchhinweis |
|---|---|---|
| `lighter_click` | Feuerzeug zünden | Einwegfeuerzeug: zwei, drei Reibrad-Klicks, dann leises Aufflammen. |
| `fire_hiss` | Feuer wird von der Flut gelöscht | Wasser auf Glut: kurzes, kräftiges Zischen mit Dampf. |
| `spark_bang` | Kurzschluss an der Steckdose | Lauter trockener Knall mit Funkenzischen. |
| `breaker_trip` | Sicherung/FI fliegt raus | Fernes, dumpfes Klacken aus dem Sicherungskasten, danach Stille (Raumton aus). |
| `spark_hiss` | Wasser erreicht die Steckdose | Knisterndes Zischen unter Wasser, kurz. |

## Effekte – UI

| Slot | Wann | Beschreibung / Suchhinweis |
|---|---|---|
| `ui_click` | Menüeintrag gewählt | Kurzer, weicher UI-Klick. |
| `cup_fill` | Tasse am Hahn oder im Klo füllen | Wasser plätschert in eine Keramiktasse, wird höher im Ton, kurz (1–2 s). |
| `logo_drop` | Startbildschirm: „Order“ fällt vom Schild | Blechschild-Teil scheppert außerhalb des Bildes auf Fliesen, kurz, leicht hallig. |
| `ui_menu_open` | Aktionsmenü öffnet | Leises Aufpoppen. |
| `ui_menu_close` | Menü abbrechen (✕/Esc) | Leises Zuklappen. |
| `ui_item_select` | Item im Inventar antippen | Kurzer Tick/Taschengeräusch. |
| `ui_item_get` | Item erhalten | Kleiner positiver Ton oder Taschen-Rascheln. |
| `ui_dialog_next` | Dialog weiterblättern | Sehr leiser Tick. |
| `ui_dialog_close` | Dialog schließen | Sehr leiser Tick, tiefer. |
| `ui_wet_touch` | UI berühren mit nassen Händen | Nasser Finger auf Glas/Display: leises Patschen oder Quietschen. |
| `ending_sting` | Ende erreicht | Kurzer Abschluss-Jingle, trocken-humorvoll. |
| `game_over_sting` | Game Over (ertrunken) | Kurzer dumpfer Abschluss, Blubbern. |
