# Buchungshelfer

Vereinfacht die Belegverwaltung für eine Buchhaltung, welche mit dem Finanz-Modul von Clubdesk gemacht wird. Diese Python-App nummeriert die Belege, versieht die PDFs mit OCR und speichert die Dateien als archivierungssichere PDF/A-2-Dateien ab.

## Voraussetzungen

Folgende Programme müssen installiert sein:

- **Python 3.13+** – [python.org](https://www.python.org/)
- **uv** – [docs.astral.sh/uv](https://docs.astral.sh/uv/)
- **Ghostscript** – [ghostscript.com](https://ghostscript.com/releases/gsdnld.html) *(Windows: bei der Installation „Add to PATH" aktivieren)*
- **Tesseract OCR** – [github.com/UB-Mannheim/tesseract](https://github.com/UB-Mannheim/tesseract/wiki) *(Windows: bei der Installation „Add to PATH" aktivieren)*

## Installation

```bash
uv sync
```

## Verwendung

```bash
uv run python main.py
```

Beim ersten Start wird eine Einrichtung durchgeführt (siehe unten). Danach startet das Programm direkt mit dem gespeicherten Monat.

### Ersteinrichtung

Beim allerersten Start werden drei Angaben abgefragt:

| Angabe | Beschreibung |
|---|---|
| **Quellordner** | Basisverzeichnis mit den Monatsordnern (`01`, `02`, … `12`) |
| **Zielordner** | Archivordner, in dem alle fertigen PDFs gespeichert werden |
| **Startmonat** | Monat, mit dem begonnen wird (z. B. `01`) |

Die Einstellungen werden in `config.ini` gespeichert.

### Ordnerstruktur

```
quellordner/          ← Quellordner (Basisverzeichnis)
├── 01/
│   ├── rechnung_strom.pdf
│   └── quittung_buero.jpg
├── 02/
│   └── rechnung_internet.pdf
├── 03/
└── …

zielordner/           ← Zielordner (Archiv)
├── B-001_rechnung_strom.pdf
└── B-002_quittung_buero.pdf
```

Alle Monate landen im selben Zielordner. Die Belegnummer stellt sicher, dass keine Duplikate entstehen.

### Ablauf pro Monat

Das Programm läuft in zwei Phasen:

**Phase 1 – Belegnummern vergeben**

Für jede Datei im Monatsordner wird eine Belegnummer (1–999) eingegeben. Das Programm formatiert diese automatisch zu `B-001`, `B-002` usw. und warnt bei Doppelvergaben. Eine leere Eingabe (nur Enter) überspringt die aktuelle Datei.

**Phase 2 – Konvertierung**

Alle Dateien werden in PDF/A-2 konvertiert. Dabei wird automatisch eine OCR-Texterkennung durchgeführt, sofern noch kein Text vorhanden ist.

### Unterstützte Dateiformate

PDF, JPG, PNG, GIF, BMP, TIFF

### Monat wechseln

Nach erfolgreicher Verarbeitung fragt das Programm, ob zum nächsten Monat gewechselt werden soll. Der aktuelle Monat wird dann in `config.ini` aktualisiert.

### Konfiguration zurücksetzen

```bash
uv run python main.py --reset
```

Löscht `config.ini`, sodass beim nächsten Start die Ersteinrichtung erneut durchgeführt wird.
