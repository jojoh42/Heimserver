# heimserver

Ein selbst gehosteter 24/7-Server für **lokale KI, NAS und Smart Home** – alles bleibt im eigenen
Netz. Ziel: so viel Alltagsarbeit wie möglich mit offenen Modellen lokal erledigen und Claude nur
noch für die schwersten Aufgaben (ohne Kundendaten) nutzen.

| Ordner | Inhalt |
|---|---|
| [`docs/plan.md`](docs/plan.md) | Hardware-Stufen, Software, Modelle, Fahrplan |
| [`secbench/`](secbench/) | Testsammlung: misst, wie gut lokale Modelle und Claude Sicherheitslücken finden |

## Nächste Bausteine

1. **secbench** – Messlatte für alle weiteren Schritte ✅ (erste Version)
2. Modell-Schalter für `secassist` (Claude ↔ lokal) inkl. Kundendaten-Regel
3. „Werkzeuge finden, Modell prüft“ (Semgrep/Bandit/abaplint + Modell als Prüfer)
4. `AGENTS.md`, OpenCode-Agenten, Scope-Guard als Plugin
5. Wissensdatenbank (OWASP, CWE, SAP-Doku) und Recherche-Werkzeug (SearXNG, Domain-Freigabeliste)
6. Auf dem Server mit Strata/Flash-Next messen und verbessern
