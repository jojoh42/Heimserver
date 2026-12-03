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

## Hilft ein größeres Modell? (Messung 3. Dezember 2026)

21 zurückgehaltene Aufgaben (12 SAP), CPU-Container mit 14 GB RAM. 30B-Modelle nur als 2-Bit-Quantisierung
(UD-Q2_K_XL) – auf dem Heimserver wären es 4 Bit, also eher besser. Schwankung ±0,04 F1.

**Beste Einstellung** (v5 + CWE-Liste + CWE-Korrektur + JSON-Modus):

| Modell | Gesamt erkannt | Gesamt F1 | SAP F1 | Fehlalarme auf sicherem Code |
|---|---|---|---|---|
| Gemma 3 4B | 59 % | 0,57 | 0,55 | 4/4 |
| Qwen3-4B-2507 | 88 % | 0,79 | 0,70 | 3/4 |
| Gemma 3 12B | 82 % | 0,78 | 0,76 | 4/4 |
| Qwen3-30B-A3B-2507 | 94 % | 0,76 | 0,77 | 4/4 |
| Qwen3-Coder-30B-A3B | 88 % | 0,77 | 0,76 | 4/4 |
| *Opus 5.5 (nur v1)* | *100 %* | *0,97* | *0,95* | *0/4* |

**Ausgangs-Prompt v1 ohne Hilfen** (zeigt, was das Modell von sich aus kann):

| Modell | Gesamt F1 | SAP F1 |
|---|---|---|
| Qwen3-4B-2507 | 0,11 | 0,00 |
| Qwen3-30B-A3B-2507 | 0,58 | 0,63 |
| Qwen3-Coder-30B-A3B | 0,65 | 0,67 |
| Opus 5.5 | 0,97 | 0,95 |
| Gemini 3 Flash (31 der 55 Aufgaben, Tageskontingent) | 0,96 | – |

Ergebnis:
- Größe hilft deutlich: Gemma 4B → 12B +0,21 F1; ohne Hilfen Qwen 4B → 30B von 0,11 auf 0,58.
- Die Hilfen (Checklisten, CWE-Liste, CWE-Korrektur) gleichen bei kleinen Modellen viel aus – mit ihnen
  landen alle lokalen Modelle bei 0,76–0,79.
- Engpass sind jetzt die **Fehlalarme auf sicherem Code** (alle lokalen Modelle, Opus keine). Nächster Hebel:
  feste SAP-Prüfregeln und Gegenprüfung, nicht noch mehr Modellgröße.

Test-Hinweis: Auf CPUs mit AMX packt llama.cpp die Gewichte um und hält sie doppelt im RAM; im Container mit
Speichergrenze half `use_extra_bufts = False` plus mmap.

## Gegenprüfung und Mehrheitsentscheid mit Qwen3-Coder-30B-A3B (3. Dezember 2026)

Trainingsaufgaben (34): ohne Zusatzschritt F1 0,88 · Gegenprüfung (`--strategy verify`) **0,92** ·
Mehrheitsentscheid aus 3 Antworten (`vote`) 0,90. Gegenprüfung als beste Variante einmal auf den
zurückgehaltenen Aufgaben (21):

| Coder-30B, zurückgehaltene Aufgaben | Gesamt F1 | SAP F1 | Fehlalarme sicherer Code | Zeit/Aufgabe |
|---|---|---|---|---|
| ohne Zusatzschritt | 0,77 | 0,76 | 4/4 | 42 s |
| mit Gegenprüfung | 0,77 | 0,76 | 4/4 | 77 s |

Ergebnis: **kein Gewinn** – der Vorsprung auf den Trainingsaufgaben lag in der Schwankung. Gegenprüfung
nicht übernehmen (kostet fast doppelte Zeit). Die Fehlalarme auf sicherem Code bleiben der Engpass.
