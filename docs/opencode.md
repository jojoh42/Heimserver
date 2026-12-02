# OpenCode als lokaler Claude-Code-Ersatz

Geprüft mit **OpenCode 1.19.6**: Agenten, Befehle, Rechte-Regeln, das Scope-Guard-Plugin und der
MCP-Server `recherche` werden geladen.

## 1. Globale Einstellungen (einmal pro Rechner)

[`../config/opencode.json`](../config/opencode.json) nach `~/.config/opencode/opencode.json` kopieren und
anpassen:
- `provider.heimserver.options.baseURL`: Adresse von LiteLLM auf dem Server (über Tailscale)
- `LITELLM_KEY` als Umgebungsvariable setzen
- `model` / `small_model`: Standardmodell und kleines Modell für Nebenaufgaben (Titel, Zusammenfassungen)
- `mcp.recherche`: Pfad zur `recherche.toml`

## 2. Projekt-Regeln (pro Repo)

Im Repo `Cybersec` liegen bereits:

| Datei | Zweck |
|---|---|
| `AGENTS.md` | Regeln wie in `CLAUDE.md` (Scope, Kundendaten, Arbeitsweise in kleinen Schritten) |
| `opencode.json` | Rechte: Bearbeiten und unbekannte Befehle nur nach Rückfrage, Lese-/Prüfbefehle erlaubt |
| `.opencode/agent/` | `security-code-reviewer`, `web-assessor`, `abap-reviewer` |
| `.opencode/command/` | `/review <pfad>`, `/bericht` |
| `.opencode/plugin/scope-guard.js` | blockiert Netzwerk-Werkzeuge außerhalb des Scopes – nutzt denselben `scope_guard.py` wie Claude Code, blockiert im Zweifel |

Plugin-Tests: `node --test tests/opencode/*.test.mjs`

## 3. Arbeiten von überall

```bash
ssh ki-server                  # über Tailscale
tmux new -s arbeit             # später: tmux attach -t arbeit
cd ~/projekte/Cybersec && opencode
```

Im Chat z. B.: `@security-code-reviewer prüfe secassist/secassist/tools.py` oder `/review secassist/`.

## 4. Kundenprojekte

- In der Scope-Datei `kundendaten: true` setzen → `secassist` verweigert die Claude-API.
- In OpenCode ein Modell **ohne** Cloud-Weg wählen (Strata/Ollama direkt oder LiteLLM-Schlüssel ohne
  `claude`), und `recherche` im Offline-Modus starten (`RECHERCHE_OFFLINE=1`).
