# Auswertung: Wie nah kommen lokale Modelle heran – und welche Hebel helfen?

Stand: 3. Dezember 2026. Gemessen mit `secbench` auf einem **Ersatzmodell** (Qwen3-4B-Instruct, 4-Bit,
nur CPU, 4 Kerne), weil der Heimserver noch nicht steht. Die absoluten Werte werden mit Qwen3.8-Flash-Next
auf dem Server deutlich höher liegen – entscheidend ist hier, **welche Hebel wie viel bringen**.

## Vorgehen

- **Trainingsaufgaben** zum Verbessern, **zurückgehaltene Kontrollaufgaben** (`split = "test"`) nur ganz am
  Ende – so fällt auf, wenn Verbesserungen nur auf die Trainingsaufgaben passen (Overfitting).
- Checklisten wurden vor den Kontrollaufgaben geschrieben; Punkte, die genau den Kontrollaufgaben entsprachen,
  wurden wieder entfernt.
- **Zufallsschwankung gemessen:** dieselbe Einstellung zweimal → 12 bzw. 11 Treffer (±1 Treffer ≈ ±0,04 F1).
  Verbesserungen darunter gelten als Zufall.
- Abbruch: zwei Runden in Folge ohne Verbesserung über der Schwankung.

## Ergebnis auf den zurückgehaltenen Aufgaben (nie zum Verbessern genutzt)

| | Lücken richtig erkannt (CWE + Stelle) | Genauigkeit | F1 |
|---|---|---|---|
| Gesamt (21 Aufgaben) – Ausgangswert | 6 % | 50 % | 0,11 |
| Gesamt – **beste Einstellung** | **88 %** | 71 % | **0,79** |
| Nur SAP (12 Aufgaben) – Ausgangswert | 0 % | – | 0,00 |
| Nur SAP – **beste Einstellung** | **80 %** | 62 % | **0,70** |

**Beste Einstellung:** Prompt v5 (Lücken-Art zuerst benennen, allgemeine + SAP-Bereichs-Checklisten,
Zeilenregel, vorhandene Prüfungen beachten) + CWE-Nachschlageliste + CWE-Korrektur + JSON-Modus.

```bash
secbench run --model <modell> --prompt v5 --cwe-list --cwe-fix --json-mode
```

## Verlauf auf den SAP-Trainingsaufgaben (21 Aufgaben, 16 Lücken; Werte mit CWE-Korrektur)

| Runde | Änderung | Erkannt | Genauigkeit | F1 | Fehlalarme auf sicherem Code | Bewertung |
|---|---|---|---|---|---|---|
| S0 | Ausgangswert | 38 % | 60 % | 0,46 | 3/5 | |
| S1 | Prompt v2 + CWE-Liste | 62 % | 71 % | 0,67 | 3/5 | ✅ echt |
| S2 | + allgemeine Checkliste | 62 % | 67 % | 0,65 | 3/5 | ➖ |
| S3 | + SAP-Checklisten (v4) | 75 % | 57 % | 0,65 | 4/5 | mehr Treffer, mehr Fehlalarme |
| **S4** | **+ Zeilenregel (v5)** | **75 %** | **71 %** | **0,73** | 3/5 | ✅ bestes |
| S5 | + Gegenprüfung (verify) | 56 % | 82 % | 0,67 | **1/5** | ❌ verwirft auch echte Treffer |
| S6 | Erklärungen auf Englisch | 69 % | 65 % | 0,67 | 3/5 | ❌ Zufall |
| S7 | S4 wiederholt | 69 % | 69 % | 0,69 | 3/5 | Schwankung ±1 Treffer |

Auf den allgemeinen Trainingsaufgaben (17): Ausgangswert 20 % → mit CWE-Korrektur + JSON-Modus 67 %.

## Was wirkt – und was nicht

| Hebel | Wirkung | Empfehlung |
|---|---|---|
| **CWE-Korrektur** (Nummer an eigene Beschreibung anpassen) | +25–40 Prozentpunkte bei kleinen Modellen | ✅ immer (kostet nichts, keine Modellaufrufe) |
| **CWE-Nachschlageliste** im Prompt | deutlich mehr richtige Nummern | ✅ |
| **SAP-Bereichs-Checklisten** | mehr Treffer bei Logikfehlern (RAP, Forms) | ✅ zusammen mit der Zeilenregel |
| **Zeilenregel** („gefährliche Operation melden, nicht die Eingabezeile“) | richtige Stelle bei fehlender Berechtigung | ✅ |
| **JSON-Modus** | kleine Verbesserung, keine kaputten Antworten | ✅ wenn der Server es kann |
| Gegenprüfung (verify) | viel weniger Fehlalarme, aber weniger Treffer | 🟡 nur für „lieber wenig, aber sicher“ |
| Erklärungen auf Englisch | keine messbare Verbesserung | ➖ |
| Mehrheitsentscheid (vote) | nicht gemessen (3× Rechenzeit auf CPU) | ⏳ auf dem Server testen |

## Größte verbleibende Schwäche

**Fehlalarme bei sicherem SAP-Code**: Das Modell meldet „fehlende Berechtigung“, obwohl ein
`AUTHORITY-CHECK` vorhanden ist, oder bewertet `cl_abap_dyn_prg=>quote` nicht als Schutz. Ein Teil der
gezählten Fehlalarme sind doppelte Meldungen zur selben echten Lücke. Nächste Schritte auf dem Server:
größeres Modell (Flash-Next), Mehrheitsentscheid, ABAP-Doku per `recherche`.

## Komplett-Test `secassist` mit lokalem Modell

Ordner mit 3 verwundbaren Dateien (Python, ABAP, Groovy), Scope mit `kundendaten: true`:

| Durchlauf | Ergebnis | Behoben |
|---|---|---|
| 1 | Werkzeugaufrufe funktionieren, aber `read_file` scheitert an Dateinamen aus `list_files` | ✅ vollständige Pfade, Auflösung im Scope |
| 2 | Dateien werden gelesen, aber Suchmuster als `r"..."` geschrieben → nie Treffer, 0 Befunde | ✅ Muster werden bereinigt, Hinweis „sofort erfassen“ |
| 3 | **SQL-Injection als bestätigter Befund an der richtigen Stelle, Bericht erstellt** – aber Kategorie „Broken Access Control“ | ✅ Kategorie-Check |

Die Kundendaten-Regel griff in allen Läufen („KI-Modell: nur lokal“). Das 4B-Modell schafft in 12 Runden
nur 1 von 3 Lücken, weil es viele Runden mit Suchen verbringt – mit Flash-Next deutlich besser zu erwarten.

## Wiederholen auf dem Server

```bash
cd secbench
secbench run --base-url http://127.0.0.1:8080/v1 --model flash-next --split train --domain sap \
  --prompt v5 --cwe-list --cwe-fix --json-mode --label "flash-next v5"
secbench run ... --split test   # Kontrolle erst am Ende
secbench report --domain sap results/*.jsonl
```

## Vergleich mit Claude Opus 5.5 (Stand 3. Dezember 2026)

Opus 5.5 hat als Claude-Code-Agent dieselben Prompts beantwortet – **Ausgangs-Prompt v1, ohne Checklisten,
ohne Hilfen**, ohne Zugriff auf die Lösungen (`secbench run --backend file --answers DIR`, zwei Durchläufe:
erst Prompts schreiben, dann Antworten bewerten).

| Zurückgehaltene Aufgaben | Opus 5.5 (v1, ohne Hilfen) | Lokal Qwen3-4B (beste Einstellung) | Lokal in % von Opus |
|---|---|---|---|
| Gesamt (21) – F1 | **0,97** (100 % erkannt, 0 Fehlalarme auf sicherem Code) | 0,79 | ≈ 81 % |
| Nur SAP (12) – F1 | **0,95** (100 % erkannt, 0 Fehlalarme) | 0,70 | ≈ 74 % |

Einordnung: Der Benchmark ist für Opus fast zu leicht (Decke erreicht). Er misst kurze Review-Aufgaben,
nicht das selbstständige Arbeiten über viele Dateien – dort ist der Abstand größer.
Gemini (3.8 Flash / Pro) konnte noch nicht gemessen werden: API überlastet (503) bzw. keine Antwort.
