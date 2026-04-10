#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Buchhaltungshelfer - Vereinfacht die Belegverwaltung
Pro Aufruf wird ein Monat verarbeitet.
"""

import os
import sys
import logging
from pathlib import Path
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
import configparser
import tempfile
import shutil

# Setze UTF-8 Encoding für Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

ocrmypdf = None
ocrmypdf_exceptions = None


CONFIG_FILE = Path(__file__).parent / "config.ini"


def ensure_runtime_dependencies():
    """Prüft benötigte Laufzeitabhängigkeiten für die Konvertierung."""
    global ocrmypdf
    global ocrmypdf_exceptions

    # Prüfe ob ocrmypdf verfügbar ist
    try:
        import ocrmypdf as _ocrmypdf
        from ocrmypdf import exceptions as _ocrmypdf_exceptions

        ocrmypdf = _ocrmypdf
        ocrmypdf_exceptions = _ocrmypdf_exceptions
    except ImportError:
        print("[X] FEHLER: ocrmypdf ist nicht installiert!")
        print("    Installiere mit: pip install ocrmypdf")
        print("    oder mit uv: uv sync")
        return False

    # Prüfe ob Ghostscript installiert ist
    gs_command = None
    for cmd in ["gswin64c", "gswin32c", "gs"]:
        if shutil.which(cmd):
            gs_command = cmd
            break

    if not gs_command:
        print("[X] FEHLER: Ghostscript ist nicht installiert!")
        print("\n    Ghostscript wird für die PDF/A-Konvertierung benötigt.")
        print("\n    Installation:")
        print("    - Ubuntu/Debian: sudo apt-get install ghostscript")
        print("    - macOS: brew install ghostscript")
        print("    - Windows: https://ghostscript.com/releases/gsdnld.html")
        return False

    # Prüfe ob Tesseract installiert ist
    if not shutil.which("tesseract"):
        print("[X] FEHLER: Tesseract OCR ist nicht installiert!")
        print("\n    Tesseract wird für OCR (Text-Erkennung) benötigt.")
        print("\n    Installation:")
        print("    - Ubuntu/Debian: sudo apt-get install tesseract-ocr")
        print("    - macOS: brew install tesseract")
        print("    - Windows: https://github.com/UB-Mannheim/tesseract/wiki")
        print("\n    Wichtig: Bei Windows 'Add to PATH' aktivieren!")
        return False

    return True


def load_config():
    """Lädt die Konfiguration aus der config.ini"""
    config = configparser.ConfigParser()

    if Path(CONFIG_FILE).exists():
        config.read(CONFIG_FILE, encoding="utf-8")
        return config

    return None


def save_config(source_base_dir, target_dir, current_month):
    """Speichert die Konfiguration in config.ini"""
    config = configparser.ConfigParser()

    config["Paths"] = {"source_base_dir": source_base_dir, "target_dir": target_dir}

    config["State"] = {"current_month": current_month}

    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        config.write(f)


def setup_first_time():
    """Erste Einrichtung - fragt nach Quell- und Zielordner"""
    print("\n>>> ERSTEINRICHTUNG")
    print("=" * 60)

    print("\nQuellordner (Basisverzeichnis)")
    print("   Dies ist der Ordner, der die Monatsordner enthält")
    print("   (z.B. ./belege, dann gibt es ./belege/01, ./belege/02, ...)")
    source_base = input("   Pfad: ").strip()

    print("\nZielordner (Archiv)")
    print("   Hier werden alle verarbeiteten PDFs gespeichert")
    target = input("   Pfad: ").strip()

    print("\nStartmonat")
    valid_months = {f"{m:02d}" for m in range(1, 13)}
    while True:
        start_month = input("   Mit welchem Monat beginnen? (01-12): ").strip().zfill(2)
        if start_month in valid_months:
            break
        print("  [!] Bitte einen gültigen Monat zwischen 01 und 12 eingeben.")

    # Validierung
    source_path = Path(source_base)
    if not source_path.exists():
        print(f"\n[!] Quellordner existiert nicht: {source_path}")
        create = input("   Soll er erstellt werden? (j/n): ").lower()
        if create == "j":
            source_path.mkdir(parents=True, exist_ok=True)
        else:
            print("[X] Abbruch")
            sys.exit(1)

    # Speichere Konfiguration
    save_config(source_base, target, start_month)
    print("\n[OK] Konfiguration gespeichert!")

    return source_base, target, start_month


def convert_to_pdfa(input_path, output_path, show_progress=True):
    """Konvertiert Dateien explizit nach PDF/A-2 mit OCRmyPDF."""
    temp_pdf = None
    try:
        # Prüfe ob es ein Bild ist (JPEG, PNG, etc.)
        if input_path.suffix.lower() in [
            ".jpg",
            ".jpeg",
            ".png",
            ".gif",
            ".bmp",
            ".tiff",
            ".tif",
        ]:
            if show_progress:
                print("  [1/2] Erstelle PDF aus Bild...", end="", flush=True)

            # Erstelle temporäres PDF aus Bild
            temp_pdf = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
            temp_pdf.close()

            # Konvertiere Bild zu PDF
            img = Image.open(input_path)

            # Bildgröße anpassen
            img_width, img_height = img.size
            aspect = img_height / img_width

            # A4 Format
            page_width, page_height = A4

            # Bild skalieren um auf A4 zu passen
            if aspect > (page_height / page_width):
                # Hochformat
                new_height = page_height - 40
                new_width = new_height / aspect
            else:
                # Querformat
                new_width = page_width - 40
                new_height = new_width * aspect

            # Zentrieren
            x = (page_width - new_width) / 2
            y = (page_height - new_height) / 2

            # PDF erstellen
            c = canvas.Canvas(temp_pdf.name, pagesize=A4)
            # Konvertiere Path zu String mit explizitem UTF-8 handling
            img_path_str = str(input_path)
            c.drawImage(img_path_str, x, y, width=new_width, height=new_height)
            c.save()

            if show_progress:
                print(" OK")

            source_pdf = temp_pdf.name
        else:
            # Bereits ein PDF
            source_pdf = str(input_path)

        # Konvertiere explizit zu PDF/A-2 mit ocrmypdf
        if show_progress:
            step = "[2/2]" if temp_pdf else "[1/1]"
            print(f"  {step} Konvertiere zu PDF/A-2 mit OCR...", end="", flush=True)

        # ocrmypdf Parameter:
        # output_type='pdfa-2': Erzwingt PDF/A-2 statt einer automatischen Ausgabe
        # skip_text=True: Überspringt OCR wenn Text bereits vorhanden
        # optimize=0: Keine Optimierung (vermeidet JBIG2 Fehler)
        # jobs=1: Ein Thread (für Stabilität)
        # pdfa_image_compression='lossless': Vermeidet den JPEG-Encoder-Bug in
        #   Ghostscript 10.6.x (nutzt stattdessen Flate/PNG-Komprimierung)
        # Bekannte Warnungen unterdrücken (GS 10.6.x JPEG-Bug wird durch
        # lossless umgangen, Metadata/Dateigröße sind rein informativ)
        ocr_logger = logging.getLogger("ocrmypdf")
        prev_level = ocr_logger.level
        ocr_logger.setLevel(logging.ERROR)
        try:
            ocrmypdf.ocr(
                source_pdf,
                str(output_path),  # Explizit zu String konvertieren
                output_type="pdfa-2",
                skip_text=True,
                optimize=0,  # Keine Optimierung - vermeidet JBIG2
                jobs=1,
                progress_bar=False,
                pdfa_image_compression="lossless",
            )
        finally:
            ocr_logger.setLevel(prev_level)

        if show_progress:
            print(" OK")

        return True

    except ocrmypdf_exceptions.PriorOcrFoundError:
        # PDF hat bereits OCR-Text, verwende es trotzdem
        if show_progress:
            print(" OK (Text bereits vorhanden)")
        return True

    except Exception as e:
        if show_progress:
            print(" FEHLER")
        print(f"  [!] Fehler bei der Konvertierung: {e}")
        return False

    finally:
        if temp_pdf:
            try:
                os.unlink(temp_pdf.name)
            except OSError:
                pass


def process_month(month_dir, target_dir):
    """Verarbeitet alle Dokumente in einem Monatsordner"""

    month_path = Path(month_dir)
    target_path = Path(target_dir)

    # Prüfe ob Verzeichnisse existieren
    if not month_path.exists():
        print(f"[X] Monatsordner nicht gefunden: {month_path}")
        return False

    if not target_path.exists():
        print(f"[+] Erstelle Zielordner: {target_path}")
        target_path.mkdir(parents=True, exist_ok=True)

    # Finde alle PDFs und Bildformate
    supported_extensions = [
        ".pdf",
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".bmp",
        ".tiff",
        ".tif",
    ]

    # Nutze set() um Duplikate zu vermeiden (Windows ist case-insensitive)
    files_set = set()
    for ext in [
        "*.pdf",
        "*.PDF",
        "*.jpg",
        "*.JPG",
        "*.jpeg",
        "*.JPEG",
        "*.png",
        "*.PNG",
        "*.gif",
        "*.GIF",
        "*.bmp",
        "*.BMP",
        "*.tiff",
        "*.TIFF",
        "*.tif",
        "*.TIF",
    ]:
        files_set.update(month_path.glob(ext))

    files = list(files_set)

    # Finde alle Dateien im Ordner (um ignorierte zu identifizieren)
    all_files = [f for f in month_path.iterdir() if f.is_file()]
    ignored_files = [
        f for f in all_files if f.suffix.lower() not in supported_extensions
    ]

    if not files and not ignored_files:
        print(f"[!] Keine Dateien gefunden in: {month_path}")
        return False

    if not files and ignored_files:
        print(f"[!] Keine unterstützten Dateien gefunden in: {month_path}")
        print(f"[!] {len(ignored_files)} Datei(en) übersprungen (nicht unterstützt):")
        for f in ignored_files[:10]:  # Max 10 anzeigen
            print(f"    - {f.name}")
        if len(ignored_files) > 10:
            print(f"    ... und {len(ignored_files) - 10} weitere")
        return False

    files.sort()  # Alphabetisch sortieren

    print(f"\n[i] {len(files)} Datei(en) gefunden in {month_path.name}")

    # Warnung für ignorierte Dateien
    if ignored_files:
        print(f"[!] {len(ignored_files)} Datei(en) übersprungen (nicht unterstützt):")
        for f in ignored_files[:5]:  # Max 5 anzeigen
            print(f"    - {f.name}")
        if len(ignored_files) > 5:
            print(f"    ... und {len(ignored_files) - 5} weitere")

    print("=" * 60)

    # PHASE 1: Alle Belegnummern eingeben
    print("\n>>> PHASE 1: Belegnummern eingeben")
    print("=" * 60)

    file_mapping = []  # Liste von (file_path, beleg_nummer, new_filename)
    used_numbers = set()  # Tracking bereits verwendeter Nummern

    # Prüfe bereits existierende Belegnummern im Zielordner
    if target_path.exists():
        for existing_file in target_path.glob("*.pdf"):
            # Extrahiere Belegnummer (alles vor dem ersten Unterstrich)
            name = existing_file.stem
            if "_" in name:
                existing_number = name.split("_", 1)[0]
                used_numbers.add(existing_number)

    if used_numbers:
        print(f"\n[i] {len(used_numbers)} Belegnummer(n) bereits im Archiv vorhanden")

    for idx, file_path in enumerate(files, 1):
        print(f"\n[{idx}/{len(files)}] Datei: {file_path.name}")

        original_name = file_path.stem
        output_path = None

        while True:  # Äussere Schleife: erlaubt neue Nummer bei Konflikt
            skip_requested = False
            # Frage nach Belegnummer mit Validierung und Auto-Formatierung
            while True:
                user_input = input("  Nummer (1-999, Enter=überspringen): ").strip()

                if not user_input:
                    print("  [>] Datei wird übersprungen")
                    skip_requested = True
                    output_path = None
                    break

                # Versuche als Zahl zu parsen und zu formatieren
                try:
                    # Entferne führende Nullen und parse als int
                    number = int(user_input)

                    # Validiere Bereich
                    if number < 1 or number > 999:
                        print("  [!] Nummer muss zwischen 1 und 999 liegen!")
                        continue

                    # Formatiere zu B-XXX
                    beleg_nummer = f"B-{number:03d}"
                    print(f"  -> Formatiert zu: {beleg_nummer}")

                except ValueError:
                    print("  [!] Bitte eine gültige Zahl eingeben (1-999)!")
                    continue

                # Prüfe auf Duplikate in dieser Sitzung
                if beleg_nummer in [item[1] for item in file_mapping]:
                    print(
                        f"  [!] Belegnummer '{beleg_nummer}' wurde bereits in dieser Sitzung verwendet!"
                    )
                    retry = input("  Trotzdem verwenden? (j/n): ").lower()
                    if retry == "j":
                        break
                    else:
                        continue

                # Prüfe auf Duplikate im Archiv
                if beleg_nummer in used_numbers:
                    print(
                        f"  [!] Belegnummer '{beleg_nummer}' existiert bereits im Archiv!"
                    )
                    retry = input("  Trotzdem verwenden? (j/n): ").lower()
                    if retry == "j":
                        break
                    else:
                        continue

                # Alles OK
                break

            if skip_requested:
                break

            # Erstelle neuen Dateinamen
            new_filename = f"{beleg_nummer}_{original_name}.pdf"
            output_path = target_path / new_filename

            # Prüfe ob Datei bereits existiert
            if output_path.exists():
                overwrite = input(
                    "  [!] Datei existiert bereits. Überschreiben? (j/n): "
                ).lower()
                if overwrite != "j":
                    andere = input("  Andere Nummer eingeben? (j/n): ").lower()
                    if andere == "j":
                        output_path = None
                        continue  # Äussere Schleife: Nummer neu eingeben
                    else:
                        print("  [>] Übersprungen")
                        output_path = None
                        break

            break  # Nummer und Dateiname bestätigt

        if output_path is None:
            continue

        file_mapping.append((file_path, beleg_nummer, output_path))
        print(f"  [OK] Wird zu: {new_filename}")

    if not file_mapping:
        print("\n[!] Keine Dateien zum Verarbeiten")
        return False

    # PHASE 2: Alle Dateien konvertieren
    print("\n\n>>> PHASE 2: Dateien konvertieren")
    print("=" * 60)

    success_count = 0
    for idx, (file_path, beleg_nummer, output_path) in enumerate(file_mapping, 1):
        print(f"\n[{idx}/{len(file_mapping)}] {file_path.name} -> {output_path.name}")

        if convert_to_pdfa(file_path, output_path):
            success_count += 1

    print("\n" + "=" * 60)
    print(
        f"[FERTIG] Verarbeitung abgeschlossen! {success_count}/{len(file_mapping)} Dateien erfolgreich"
    )
    return success_count == len(file_mapping)


def get_next_month(current_month):
    """Berechnet den nächsten Monat"""
    month_num = int(current_month)
    next_month = month_num + 1
    if next_month > 12:
        next_month = 1
    return str(next_month).zfill(2)


def main():
    """Hauptfunktion"""
    print("=" * 60)
    print("  BUCHHALTUNGSHELFER")
    print("=" * 60)

    if not ensure_runtime_dependencies():
        sys.exit(1)

    # Lade oder erstelle Konfiguration
    config = load_config()

    if config is None:
        # Erste Einrichtung
        source_base, target_dir, current_month = setup_first_time()
    else:
        # Lade aus Config
        source_base = config.get("Paths", "source_base_dir")
        target_dir = config.get("Paths", "target_dir")
        current_month = config.get("State", "current_month")

        print(f"\nQuellordner: {source_base}")
        print(f"Zielordner: {target_dir}")
        print(f"Aktueller Monat: {current_month}")

    # Baue Pfad zum Monatsordner
    month_dir = Path(source_base) / current_month

    print(f"\n[i] Verarbeite: {month_dir}")
    print("=" * 60)

    # Verarbeite den Monat
    success = process_month(month_dir, target_dir)

    if success:
        # Frage nach nächstem Monat
        print("\n" + "=" * 60)
        next_month = get_next_month(current_month)
        proceed = input(
            f"[?] Zum nächsten Monat ({next_month}) wechseln? (j/n): "
        ).lower()

        if proceed == "j":
            save_config(source_base, target_dir, next_month)
            print(f"[OK] Auf Monat {next_month} aktualisiert")
        else:
            print(f"[i] Monat bleibt bei {current_month}")
    else:
        print(
            "[!] Nicht alle Dateien konnten verarbeitet werden. Monat wird nicht automatisch gewechselt."
        )
        print(f"[i] Monat bleibt bei {current_month}")

    print(
        "\n[i] Tipp: Mit 'python main.py --reset' kannst du die Config zurücksetzen"
    )


if __name__ == "__main__":
    try:
        # Prüfe auf Reset-Flag
        if len(sys.argv) > 1 and sys.argv[1] == "--reset":
            if Path(CONFIG_FILE).exists():
                Path(CONFIG_FILE).unlink()
                print("[OK] Konfiguration zurückgesetzt")
            else:
                print("[i] Keine Konfiguration vorhanden")
            sys.exit(0)

        main()
    except KeyboardInterrupt:
        print("\n\n[!] Programm abgebrochen")
        sys.exit(0)
