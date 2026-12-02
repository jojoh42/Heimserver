# secbench – wie gut finden Modelle Sicherheitslücken?

Eine eigene, kleine Testsammlung, mit der du **jedes Modell gleich prüfst**: lokale Modelle
(Ollama, llama.cpp, Strata, LiteLLM) und Claude. Jede Aufgabe ist ein Code-Ausschnitt mit
bekannten Lücken (oder bewusst sicherer Code). secbench schickt den Code ans Modell, liest die
Befunde als JSON aus und zählt automatisch:

| Kennzahl | Bedeutung |
|---|---|
| **Gefunden (CWE + Stelle)** | richtige Zeile **und** passende Schwachstellen-Art (CWE) |
| **Stelle gefunden** | richtige Zeile, CWE egal – zeigt, ob das Modell „etwas gesehen“ hat |
| **Genauigkeit** | Anteil der gemeldeten Befunde, die echt sind (wenig Fehlalarme = hoch) |
| **F1** | Mischung aus beidem, gut für schnelle Vergleiche |
| **Fehlalarme auf sicherem Code** | meldet das Modell Lücken, wo keine sind? |
| **Gültiges JSON** | hält sich das Modell ans Antwortformat? (wichtig für Agenten) |

Mitgeliefert: **17 Aufgaben** in Python, JavaScript, PHP, Java und **ABAP**, darunter Logikfehler
(IDOR, fehlende `AUTHORITY-CHECK`) und drei sichere Gegenbeispiele.

## Installation

```bash
cd secbench
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'          # mit Claude-Anbindung: pip install -e '.[dev,anthropic]'
pytest -q                        # alles grün? Dann passt die Installation
secbench list                    # Aufgaben anzeigen
secbench run --backend selftest  # Probelauf ohne Modell (muss 100 % ergeben)
```

## Modelle testen

```bash
# Ollama (z. B. auf deinem jetzigen PC mit der RTX 3060)
ollama pull qwen3:14b
secbench run --model qwen3:14b --label "qwen3-14b"

# Strata (Flash-Next) über die OpenAI-kompatible Schnittstelle
secbench run --base-url http://127.0.0.1:8080/v1 --model flash-next --label "flash-next-iq3s"

# LiteLLM auf dem Heimserver (über Tailscale)
secbench run --base-url https://ki-server.<dein-netz>.ts.net/v1 --api-key "$LITELLM_KEY" --model coder

# Claude zum Vergleich (schickt die Aufgaben an Anthropic – nur mit erfundenem Code!)
export ANTHROPIC_API_KEY=...
secbench run --backend anthropic --yes-cloud --label "opus-5.5"
```

Nützliche Optionen: `--task <id>` (einzelne Aufgabe, mehrfach möglich), `--language abap`,
`--json-mode` (wenn der Server JSON-Modus kann), `--lang en` (Erklärungen auf Englisch),
`--effort` (Denktiefe bei Claude).

## Ergebnisse vergleichen

Jeder Lauf landet als JSONL-Datei in `results/` (mit Rohantworten zum Nachlesen).

```bash
secbench report results/*.jsonl            # Vergleichstabelle aller Läufe
secbench report --details results/<lauf>.jsonl   # Ergebnis pro Aufgabe
```

## Eigene Aufgaben

Lege TOML-Dateien in einen Ordner und starte mit `--tasks <ordner>`. Vorlage:

```toml
id = "mein-fall"
title = "Kurze Beschreibung, ohne die Lösung zu verraten"
language = "python"
kind = "vuln"              # oder "safe" für sicheren Code
code = '''
...
'''

[[expected]]
cwe = "CWE-89"
also_accept = ["CWE-943"]  # weitere CWEs, die als richtig gelten
lines = [7, 8]             # Zeilenbereich der Lücke (± 2 Zeilen Toleranz)
hint = "SELECT"            # muss in diesen Zeilen stehen – fängt Tippfehler ab
optional = false           # true = wird nicht als verpasst/Fehlalarm gezählt
description = "..."
```

**Datenschutz:** Kundencode gehört **nur** in Läufe gegen lokale Modelle. Eigene Aufgaben mit
echtem Code nie mit `--backend anthropic` ohne `--base-url` ausführen.

## Grenzen

- Die Bewertung prüft Zeile und CWE, nicht die Qualität der Erklärung.
- Kleine Sammlung: Unterschiede von ein, zwei Treffern sind noch kein Beweis. Am meisten
  bringt es, die Sammlung mit Fällen aus deiner eigenen Arbeit zu erweitern (ohne Kundendaten).
