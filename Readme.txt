HiDrive-Dateiinventare erstellen und vergleichen
==============================================

Zweck
-----
Das Projekt exportiert Dateiinformationen aus STRATO HiDrive und einem
lokalen Verzeichnis nach CSV. Anschließend lassen sich die Inventare anhand
normalisierter Dateipfade vergleichen. Es werden keine Dateien synchronisiert
oder gelöscht. Bestehende CSV-Ausgabedateien werden überschrieben.

Die Beschreibung bezieht sich auf den vorhandenen Quellcode. Das im Auftrag
als Path2Csv.py bezeichnete Skript heißt hier tatsächlich Path2ToCsv.py.

Voraussetzungen
---------------
Python 3 und für HiDrive.py zusätzlich das Paket requests:

    python -m pip install requests

Alle folgenden Aufrufe erfolgen im Projektverzeichnis. Pfade mit Leerzeichen
müssen in Anführungszeichen stehen. Path2ToCsv.py benötigt hidrive_hash.py
im selben Verzeichnis. Für den lokalen Export und Vergleich wird keine
HiDrive-Anmeldung benötigt.

1. HiDrive.py: Analyse und Benutzung
----------------------------------
Das Skript liest Dateien rekursiv über die HiDrive-HTTP-API aus. Trotz des
Projektordnernamens verwendet es hierfür kein WebDAV. Pro Datei werden Pfad,
Name, Größe, Änderungsdatum und der vom Server gelieferte chash exportiert.
Dateiinhalte werden nicht heruntergeladen. Ordner werden durchlaufen, aber
nicht als eigene CSV-Zeilen gespeichert.

Konfiguration über Umgebungsvariablen, Beispiel für PowerShell:

    $env:STRATO_CLIENT_ID = "DEINE_CLIENT_ID"
    $env:STRATO_CLIENT_SECRET = "DEIN_CLIENT_SECRET"
    $env:STRATO_USERNAME = "DEIN_HIDRIVE_BENUTZERNAME"

Die vorhandene .env-Datei wird vom Skript nicht automatisch eingelesen.
Für die OAuth-Anwendung wird die Redirect-URI http://localhost:3580/ verwendet.
Beim ersten Aufruf öffnet sich ein Browser zur Autorisierung. Das Skript
fordert aktuell den Scope admin,rw an. Tokens werden in hidrive_tokens.json
im aktuellen Arbeitsverzeichnis gespeichert. Bei weiteren Aufrufen versucht
es, das Access-Token mit dem gespeicherten Refresh-Token zu erneuern.
Zugangsdaten und Tokens vertraulich behandeln und nicht ins Repository aufnehmen.

Beispiel:

    python HiDrive.py --path "Eigene Dateien" --csv hidrive.csv

Optionen:
    --path   Unterverzeichnis relativ zu /users/STRATO_USERNAME/
             Standard: Eigene Bilder
    --csv    Ausgabedatei; Standard: hidrive.csv

CSV-Spalten: Pfad,Name,Größe (Bytes),Geändert,Hash
Kodierung: UTF-8; Trennzeichen: Komma.
Das Datum wird in der lokalen Zeitzone des ausführenden Rechners formatiert.

Grenzen des aktuellen Codes:
- Die Anmeldung erfolgt bereits vor der Argumentauswertung. Auch --help kann
  deshalb eine Anmeldung bzw. Token-Erneuerung auslösen.
- Bei einem Fehler beim Lesen eines Verzeichnisses wird eine Meldung ausgegeben;
  der Export kann trotzdem mit einer unvollständigen Dateiliste weiterlaufen.
- HTTP-Anfragen besitzen keinen expliziten Timeout und keine Wiederholungslogik.
- Eine gesonderte Behandlung paginierter API-Antworten ist nicht implementiert.

2. Path2ToCsv.py: Analyse und Benutzung
-------------------------------------
Das Skript durchsucht ein lokales Verzeichnis rekursiv, sortiert die gefundenen
Dateipfade und exportiert dieselben fünf Spalten wie HiDrive.py. Der Pfad wird
absolut ausgegeben; unter Windows enthält er Laufwerksbuchstaben und Backslashes.
Verzeichnisse selbst werden nicht exportiert.

Beispiel:

    python Path2ToCsv.py "D:\Sicherung\Eigene Dateien" local.csv

Argumente:
    1. Verzeichnis: Pflichtangabe
    2. Ausgabedatei: optional; Standard: hidrive_chash.csv

CSV-Spalten: Pfad,Name,Größe (Bytes),Geändert,Hash
Kodierung: UTF-8; Trennzeichen: Komma.

Der Hash wird durch hidrive_hash.py berechnet. Diese Implementierung liest
4096-Byte-Blöcke, verwendet SHA-1 und aggregiert Blockhashes. Es handelt sich
nicht um einen gewöhnlichen SHA-1-Hash der gesamten Datei. Die Kompatibilität
mit serverseitigem HiDrive-chash wird durch diese Dokumentation nicht bestätigt.
Ein Abgleich bekannter identischer Dateien ist vor produktiver Nutzung sinnvoll.

Bei einem Fehler beim Lesen einer Datei schreibt das Skript Größe 0, ein leeres
Datum und "FEHLER: ..." in die Hashspalte. Solche Zeilen müssen geprüft werden.
Alle Dateipfade und die Blockhashes einer Datei werden im Arbeitsspeicher gehalten.
Die Ausgabe sollte außerhalb des gescannten Verzeichnisses liegen: Eine bereits
vorhandene Ausgabedatei innerhalb des Verzeichnisses kann selbst erfasst werden.

3. compare_csv.py: Analyse und Benutzung
--------------------------------------
Das Skript lädt zwei Inventare und vergleicht Datensätze anhand ihres Pfades.
Die Eingabedateien bleiben unverändert. Die Normalisierung erfolgt nur im Speicher:
- Backslashes werden durch / ersetzt.
- Ein führender Laufwerksbuchstabe einschließlich Doppelpunkt wird entfernt.
- Mehrfache / werden zusammengefasst; führende und abschließende / entfernt.
- Optional wird pro Eingabe ein eigener Pfadanfang entfernt.

Beispiel für den vollständigen Ablauf:

    python HiDrive.py --path "Eigene Dateien" --csv hidrive.csv
    python Path2ToCsv.py "D:\Sicherung\Eigene Dateien" local.csv
    python compare_csv.py hidrive.csv local.csv --prefix1 "/users/andjelkovic" --prefix2 "D:\Sicherung" --output result.csv

Damit werden beispielsweise diese Pfade demselben Vergleichspfad zugeordnet:
    /users/andjelkovic/Eigene Dateien/beispiel.txt
    D:\Sicherung\Eigene Dateien\beispiel.txt
Vergleichspfad: Eigene Dateien/beispiel.txt

Der Benutzername im Beispiel muss zum tatsächlichen CSV-Inhalt passen.
Präfixe werden genauso wie Pfade normalisiert. Sie müssen an einer vollständigen
Pfadsegmentgrenze passen. Ein nicht passender Pfad führt zum Abbruch; Präfixe
dienen nicht als Filter. Auch doppelte normalisierte Vergleichspfade führen
zum Abbruch, damit keine Datensätze unbemerkt überschrieben werden.

Standardmäßig wird nur die Hashspalte verglichen. Fehlende Pfade werden immer
gemeldet. Zusätzliche Spalten werden ausdrücklich ausgewählt:

    python compare_csv.py hidrive.csv local.csv --prefix1 "/users/andjelkovic" --prefix2 "D:\Sicherung" --compare Hash Name "Größe (Bytes)" Datum --output result.csv

Optionen:
    --prefix1 TEXT    Zu entfernender Pfadanfang in CSV 1; Standard: keiner
    --prefix2 TEXT    Zu entfernender Pfadanfang in CSV 2; Standard: keiner
    --compare ...     Auswahl: Hash, Name, "Größe (Bytes)", Datum
                      Standard: Hash. Eine eigene Auswahl ersetzt den Standard;
                      Hash deshalb bei Bedarf ausdrücklich mit angeben.
    --ignore-case     Groß-/Kleinschreibung bei Pfaden und Präfixen ignorieren
    --delimiter ";"  Trennzeichen explizit setzen; auch Komma und Tab erlaubt
    --encoding NAME   Eingabekodierung; Standard: utf-8-sig
    --output DATEI    Ergebnis zusätzlich als CSV speichern
    --help            Hilfe anzeigen

Ohne --delimiter werden Komma, Semikolon und Tab automatisch erkannt.
--delimiter und --encoding gelten jeweils für beide Eingabedateien.
Die erste nicht leere Zeile wird als Kopfzeile übersprungen, wenn ihre erste
Spalte Pfad lautet (unabhängig von Groß-/Kleinschreibung und äußeren Leerzeichen).
CSV ohne Kopfzeile wird ebenfalls unterstützt. Jede Zeile muss fünf Spalten
in folgender Reihenfolge enthalten:
    Pfad, Name, Größe (Bytes), Datum bzw. Geändert, Hash
Die Zuordnung erfolgt nach Position, nicht nach den Namen der Kopfzeile.

Alle ausgewählten Werte werden als exakte Zeichenketten verglichen. Es erfolgt
keine Umrechnung von Größen oder Datumsformaten. --ignore-case wirkt nicht auf
Hash oder Name. Unterschiedliche Zeitzonen oder Zeitstempel können daher auch
bei gleichem Inhalt zu Datumsabweichungen führen. Der Pfad ist immer der Schlüssel
und muss nicht zusätzlich unter --compare angegeben werden.

Ergebnis auf der Konsole und optional in der Ergebnisdatei:
    Fehlt in CSV 1   Pfad existiert ausschließlich in CSV 2
    Fehlt in CSV 2   Pfad existiert ausschließlich in CSV 1
    Abweichung       Ausgewählte Spalte enthält unterschiedliche Werte

Ergebnis-CSV: Status,Pfad,Spalte,Wert CSV 1,Wert CSV 2
Kodierung: UTF-8 mit BOM; Trennzeichen: Komma.
Bei fehlenden Pfaden bleiben Spalte und Werte leer. Für jede abweichende Spalte
entsteht eine eigene Ergebniszeile. Die Anzahl der Ergebniszeilen entspricht
deshalb nicht zwangsläufig der Anzahl betroffener Dateien.

Rückgabecodes:
    0 = keine Unterschiede
    1 = Unterschiede oder fehlende Pfade
    2 = Fehler beim Einlesen, Validieren oder Schreiben
In PowerShell kann der Rückgabecode über $LASTEXITCODE abgefragt werden.
Die Ergebnisdatei darf nicht dieselbe Datei wie eine der Eingaben sein.

Vorschläge zur Umbenennung
-------------------------
Einheitliche englische Namen in snake_case beschreiben die Aufgabe klar:

    Bisher             Vorschlag
    HiDrive.py         export_hidrive_inventory.py
    Path2ToCsv.py      export_local_inventory.py
    compare_csv.py     compare_file_inventories.py

"inventory" verdeutlicht, dass Dateimetadaten und Hashwerte exportiert werden.
Die beiden Exporter sind an export_ und ihrer Datenquelle erkennbar; der
Vergleicher beschreibt die fachliche Aufgabe statt nur das CSV-Dateiformat.
Es wurden hier nur Namen vorgeschlagen, keine Skripte umbenannt.
Nach einer Umbenennung müssen Aufrufe, Editor-Konfigurationen und die Beispiele
dieser Readme entsprechend angepasst werden. hidrive_hash.py bleibt als
Hilfsmodul für den lokalen Export erforderlich.
