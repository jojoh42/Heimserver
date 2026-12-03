# Plan: Heim-KI-Server (Stand Dezember 2026)

Preise sind grobe Gebrauchtpreise aus Kleinanzeigen-Recherchen Ende November 2026; RAM und
Grafikkarten sind wegen der Speicherknappheit deutlich teurer als früher.

## Hardware

| Teil | Plan | Status |
|---|---|---|
| GPU | RTX 3060 12 GB | vorhanden |
| CPU | Ryzen 5 3xxx (kein G-Modell!), später optional Ryzen 7 5700X | vorhanden (Modell prüfen) |
| Mainboard | B550, 4 RAM-Slots, 2. PCIe-Slot, möglichst 6 SATA | vorhanden (Modell prüfen) |
| RAM | 48 GB DDR4 (2× 16 GB dazu) – nicht mehr, Desktop-RAM wandert 2027 nicht mit | 2× 8 GB vorhanden |
| System-SSDs | 3× Micron 1100 256 GB (M.2 SATA) – zwei gespiegelt fürs System | vorhanden |
| Modell-SSD | NVMe ab 1 TB (Marke, Gesundheit 90 %+) | fehlt |
| Netzteil | Markengerät **1200 W, ATX 3.1** – wandert mit auf die große Plattform | prüfen |
| Gehäuse | ATX-Tower mit Festplattenplätzen | prüfen |

### Ausbaustufen

| Stufe | Was | Wirkung |
|---|---|---|
| 1 | Basis mit 16 GB RAM | Ollama mit kleinen Modellen, Server einrichten |
| 2 | **48 GB RAM** | Qwen3-Coder-30B-A3B (Q4) im Alltag; Qwen3.8-Flash-Next (Strata, IQ2_XS) |
| 3 | zweite RTX 3060 | ~50 Token/s, mit OpenCode getestet; Qwen3.8-27B komplett auf GPUs |
| 4 | NAS-Platten (Spiegel) + Backup-Platte | Fotos/Dateien |
| 2027/28 | Wechsel auf EPYC + mehrere GPUs – siehe „Ausbauplan 2027/28“ | große Modelle wie DeepSeek V4 Flash |

Nicht kaufen: Tesla K80/M10/M40/P40/P100, V100 (Software-Sackgasse), CMP-Mining-Karten,
G-Prozessoren (nur PCIe 3.0 / laufen nicht auf B550), Registered-Server-RAM (läuft nicht auf B550).

## Ausbauplan 2027/28 (mehrere GPUs)

Grundsatz: Heute nur Teile kaufen, die mitwandern (GPUs, Netzteil, SSDs). Vor jedem Kauf mit `secbench`
messen, ob das nächstgrößere Modell für die eigene Arbeit wirklich besser ist (Stand 12/2026: 4B → 30B
klar besser; Engpass sind Fehlalarme, nicht nur Größe).

**Phase A – jetzt bis Mitte 2027: vorhandenes B550-System**
- RTX 3060 12 GB, 48 GB DDR4, NVMe 1 TB, Netzteil 1200 W (ATX 3.1, wandert mit).
- Modelle: Qwen3-Coder-30B-A3B (Q4, Experten teils im RAM via `--n-cpu-moe`), Strata für Qwen3.8-Flash-Next.
- Gehäuse: Schublade mit Zu-/Abluft und Temperaturüberwachung.

**Phase B – 2027: Plattformwechsel auf EPYC (SP3, DDR4)**
| Teil | Wahl | Hinweis |
|---|---|---|
| Board | Supermicro H11SSL-i **Rev. 2.0** (günstig) · ASRock Rack ROMED8-2T (7× x16, beste Wahl) · Huananzhi H12D-8D | ATX; Rev. 1.x kann kein EPYC 7002 |
| CPU | **EPYC 7003 (Milan)**, z. B. 7543 – nur mit ROMED8-2T/H12D-8D; auf H11SSL-i Rev. 2.0 nur **7002 (Rome)**, z. B. 7532 | Speicherbandbreite hängt an der CCD-Zahl, erkennbar am L3-Cache (32 MB je CCD): 256 MB = 8 CCDs (ideal), 128 MB = 4 CCDs (gut, z. B. 7302, 7313), ≤ 64 MB meiden (z. B. 7232P, 7282) |
| RAM | **8× 32 GB DDR4-3200 ECC-RDIMM = 256 GB**, alle 8 Kanäle bestückt | erst kaufen, wenn die RAM-Preise fallen |
| Kühler | SP3/TR4-Kühler (z. B. Noctua NH-U14S TR4-SP3) | |
| GPUs | 3060 umziehen, zweite Karte dazu | |
| Neue Modelle | DeepSeek V4 Flash (284B MoE) mit Experten im RAM; Qwen3.8-27B komplett auf GPUs | Tempo vorher messen |

**Phase C – 2028: GPUs nachkaufen, wenn die Preise sinken**
- Ziel: 4 Karten, **72–96 GB VRAM**. Maßstab ist VRAM pro Euro und pro Steckplatz – typische Kandidaten:
  gebrauchte RTX 3090 (24 GB), RTX 5090 (32 GB), je nach Preis 2028. NVIDIA bleiben (CUDA, llama.cpp, vLLM).
- Karten dürfen gemischt werden (llama.cpp verteilt nach Speicher); Leistung je Karte per `nvidia-smi -pl`
  begrenzen (z. B. 3090 auf ~250 W).
- Netzteil: bei 4 großen Karten 1600 W oder zweites Netzteil; Aufbau als offener Rahmen mit PCIe-4.0-Risern
  (in die Schublade passen 4 Karten nicht).
- Modelle: gpt-oss-120b komplett auf GPUs, große MoE-Modelle mit mehr Schichten auf den GPUs.

**Stromkosten im Blick:** EPYC-System mit 4 Karten im Leerlauf grob 120–200 W → etwa 1.000–1.750 kWh im
Jahr. Leerlauf vor dem Kauf messen; Karten im Leerlauf mit `nvidia-smi --persistence-mode` und niedrigem
Powerlimit betreiben.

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
