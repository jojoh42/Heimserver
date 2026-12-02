# Plan: Heim-KI-Server (Stand Dezember 2026)

Preise sind grobe Gebrauchtpreise aus Kleinanzeigen-Recherchen Ende November 2026; RAM und
Grafikkarten sind wegen der Speicherknappheit deutlich teurer als früher.

## Hardware

| Teil | Plan | Status |
|---|---|---|
| GPU | RTX 3060 12 GB | vorhanden |
| CPU | Ryzen 5 3xxx (kein G-Modell!), später optional Ryzen 7 5700X | vorhanden (Modell prüfen) |
| Mainboard | B550, 4 RAM-Slots, 2. PCIe-Slot, möglichst 6 SATA | vorhanden (Modell prüfen) |
| RAM | 64 GB DDR4 (4× 16 GB, z. B. Desktop oder ECC-UDIMM) | 2× 8 GB vorhanden |
| System-SSDs | 3× Micron 1100 256 GB (M.2 SATA) – zwei gespiegelt fürs System | vorhanden |
| Modell-SSD | NVMe ab 1 TB (Marke, Gesundheit 90 %+) | fehlt |
| Netzteil | Markengerät ab 750 W | prüfen |
| Gehäuse | ATX-Tower mit Festplattenplätzen | prüfen |

### Ausbaustufen

| Stufe | Was | Wirkung |
|---|---|---|
| 1 | Basis mit 16 GB RAM | Ollama mit kleinen Modellen, Server einrichten |
| 2 | **64 GB RAM** | Qwen3.8-Flash-Next (Strata, IQ3_S) – stärkstes lokales Modell |
| 3 | zweite RTX 3060 | ~50 Token/s, mit OpenCode getestet; Qwen3.8-27B komplett auf GPUs |
| 4 | NAS-Platten (Spiegel) + Backup-Platte | Fotos/Dateien |
| später (ab ~2028) | Wechsel auf AM5 + DDR5 (128–256 GB) | große Modelle wie DeepSeek V4 Flash |

Nicht kaufen: Tesla K80/M10/M40/P40/P100, V100 (Software-Sackgasse), CMP-Mining-Karten,
G-Prozessoren (nur PCIe 3.0 / laufen nicht auf B550), Registered-Server-RAM (läuft nicht auf B550).

## Software

| Bereich | Software |
|---|---|
| System | Ubuntu Server 24.04 LTS, verschlüsselt, automatische Sicherheitsupdates |
| Große Modelle | Strata (nur aus github.com/Niko1221/Strata) |
| Kleine Modelle | Ollama / llama.cpp |
| Chat | Open WebUI (eigene Konten pro Person) |
| Modell-Vermittlung | LiteLLM (Routing, Fallbacks, Kundendaten-Regeln) |
| Coding im Terminal | OpenCode (dazu Qwen Code, Aider) – über SSH + tmux von überall |
| Agenten | Gitea + Actions, n8n, cron |
| NAS / Bilder | ZFS-Spiegel, Samba, Immich |
| Smart Home | Home Assistant, Frigate |
| Fernzugriff | Tailscale (Anschluss nutzt DS-Lite), Reserve: WireGuard der FRITZ!Box über IPv6 |
| Recherche | SearXNG mit Domain-Freigabeliste |

## Modelle

| Zweck | Modell |
|---|---|
| Schnell / Routing | Qwen3 4B/8B |
| Alltag | Qwen3.6-35B-A3B |
| Coding / schwere Aufgaben | Qwen3.8-Flash-Next (Strata, IQ3_S); ohne Strata: Qwen3-Coder-Next |
| Mit 2 GPUs zusätzlich | Qwen3.8-27B |
| Bilder | gemma3:12b |
| Notfall | Claude-API mit Ausgabenlimit – nie mit Kundendaten |

## Regeln

- Kundendaten und Kundencode verlassen den Server nicht.
- Scope-Datei und Scope-Guard gelten auch für lokale Agenten.
- Jede Änderung an Modellen/Prompts mit `secbench` messen, bevor sie übernommen wird.
