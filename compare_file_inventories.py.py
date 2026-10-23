"""Vergleicht Datei-Inventare, ohne die CSV-Quelldateien zu verändern."""

import argparse
import csv
import re
import sys
from pathlib import Path


COLUMNS = ("Pfad", "Name", "Größe (Bytes)", "Datum", "Hash")


def normalize_path(value):
    value = value.replace("\\", "/")
    value = re.sub(r"^[A-Za-z]:", "", value)
    return re.sub(r"/+", "/", value).strip("/")


def read_inventory(filename, prefix, delimiter, encoding, ignore_case):
    entries = {}
    prefix = normalize_path(prefix)
    with open(filename, encoding=encoding, newline="") as source:
        sample = source.read(65536)
        source.seek(0)
        if delimiter is None:
            try:
                delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
            except csv.Error:
                delimiter = ","
        reader = csv.reader(source, delimiter=delimiter, strict=True)
        first_row = True
        for row in reader:
            if not row:
                continue
            if first_row and row[0].lstrip("\ufeff").strip().casefold() == "pfad":
                if len(row) != len(COLUMNS):
                    raise ValueError(f"{filename}, Zeile {reader.line_num}: Kopfzeile muss 5 Spalten enthalten")
                first_row = False
                continue
            first_row = False
            if len(row) != len(COLUMNS):
                raise ValueError(f"{filename}, Zeile {reader.line_num}: Erwartet 5 Spalten, erhalten {len(row)}")
            path = normalize_path(row[0])
            if prefix:
                if ignore_case:
                    matches = path.casefold().startswith(prefix.casefold() + "/")
                    equals = path.casefold() == prefix.casefold()
                else:
                    matches = path.startswith(prefix + "/")
                    equals = path == prefix
                if equals:
                    path = ""
                elif matches:
                    path = path[len(prefix) + 1:]
                else:
                    raise ValueError(f"{filename}, Zeile {reader.line_num}: Pfad {row[0]!r} beginnt nicht mit Präfix {prefix!r}")
            key = path.casefold() if ignore_case else path
            if key in entries:
                raise ValueError(f"{filename}, Zeile {reader.line_num}: Doppelter Vergleichspfad {path!r}")
            entries[key] = (path, dict(zip(COLUMNS, row)))
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv1", type=Path)
    parser.add_argument("csv2", type=Path)
    parser.add_argument("--prefix1", default="", help="Zu ignorierender Pfadanfang in CSV 1")
    parser.add_argument("--prefix2", default="", help="Zu ignorierender Pfadanfang in CSV 2")
    parser.add_argument("--compare", nargs="+", choices=COLUMNS[1:], default=["Hash"], help="Zu vergleichende Spalten (Standard: Hash)")
    parser.add_argument("--ignore-case", action="store_true", help="Groß-/Kleinschreibung nur bei Pfaden ignorieren")
    parser.add_argument("--delimiter", choices=[",", ";", "\t"], help="CSV-Trennzeichen (Standard: automatisch)")
    parser.add_argument("--encoding", default="utf-8-sig", help="Eingabekodierung (Standard: utf-8-sig)")
    parser.add_argument("--output", type=Path, help="Ergebnis zusätzlich als CSV speichern")
    args = parser.parse_args()
    try:
        if args.output and args.output.resolve() in (args.csv1.resolve(), args.csv2.resolve()):
            raise ValueError("Die Ergebnisdatei darf keine Quelldatei sein")
        left = read_inventory(args.csv1, args.prefix1, args.delimiter, args.encoding, args.ignore_case)
        right = read_inventory(args.csv2, args.prefix2, args.delimiter, args.encoding, args.ignore_case)
        results = []
        for key in sorted(left.keys() | right.keys()):
            if key not in left:
                results.append(("Fehlt in CSV 1", right[key][0], "", "", ""))
            elif key not in right:
                results.append(("Fehlt in CSV 2", left[key][0], "", "", ""))
            else:
                for column in dict.fromkeys(args.compare):
                    if left[key][1][column] != right[key][1][column]:
                        results.append(("Abweichung", left[key][0], column, left[key][1][column], right[key][1][column]))
        for status, path, column, value1, value2 in results:
            print(f"{status}: {path}" + (f" | {column}: {value1!r} <> {value2!r}" if column else ""))
        print(f"Pfade: CSV 1={len(left)}, CSV 2={len(right)}; Ergebniszeilen: {len(results)}")
        if args.output:
            with args.output.open("w", encoding="utf-8-sig", newline="") as target:
                writer = csv.writer(target)
                writer.writerow(("Status", "Pfad", "Spalte", "Wert CSV 1", "Wert CSV 2"))
                writer.writerows(results)
        return 1 if results else 0
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
