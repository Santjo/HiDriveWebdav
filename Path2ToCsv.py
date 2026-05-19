import csv
import sys
from datetime import datetime
from pathlib import Path
from hidrive_hash import hidrive_chash
from math import ceil



def scan_directory(directory: str, csv_output: str):
    root = Path(directory).resolve()

    if not root.is_dir():
        print(f"Fehler: '{directory}' ist kein gültiges Verzeichnis.")
        sys.exit(1)

    # Alle Dateien rekursiv sammeln
    all_files = sorted([p for p in root.rglob("*") if p.is_file()])
    total     = len(all_files)

    print(f"Verzeichnis : {root}")
    print(f"Gefundene Dateien: {total}")
    print(f"CSV-Ausgabe : {csv_output}\n")

    with open(csv_output, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Pfad", "Name", "Größe (Bytes)", "Geändert", "Hash"])

        for i, filepath in enumerate(all_files, 1):
            # Fortschritt
            print(f"\r  [{i:>{len(str(total))}}/{total}]  {str(filepath)[-70:]:<70}", end="", flush=True)

            try:
                stat  = filepath.stat()
                size  = stat.st_size
                mtime = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                chash = hidrive_chash(str(filepath))
            except Exception as e:
                size  = 0
                mtime = ""
                chash = f"FEHLER: {e}"

            writer.writerow([
                str(filepath),
                filepath.name,
                size,
                mtime,
                chash
            ])

    print(f"\n\nFertig! {total} Dateien in '{csv_output}' gespeichert.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python Path2ToCsv.py <verzeichnis> [ausgabe.csv]")
        sys.exit(1)

    directory  = sys.argv[1]
    csv_output = sys.argv[2] if len(sys.argv) > 2 else "hidrive_chash.csv"

    scan_directory(directory, csv_output)