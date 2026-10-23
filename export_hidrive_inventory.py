import sys
import requests
import webbrowser
import json
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote
import argparse
import csv
from datetime import datetime

# ─── Konfiguration ───────────────────────────────────────────────
CLIENT_ID     = os.environ.get("STRATO_CLIENT_ID", "")
CLIENT_SECRET = os.environ.get("STRATO_CLIENT_SECRET", "")
USERNAME      = os.environ.get("STRATO_USERNAME", "")
REDIRECT_URI  = "http://localhost:3580/" 
TOKEN_FILE    = "hidrive_tokens.json"
# ─────────────────────────────────────────────────────────────────

PORT = urlparse(REDIRECT_URI).port or 80

def save_tokens(tokens):
    with open(TOKEN_FILE, "w") as f:
        json.dump(tokens, f)

def load_tokens():
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE) as f:
            return json.load(f)
    return None

def refresh_access_token(refresh_token):
    response = requests.post(
        "https://my.hidrive.com/oauth2/token",
        data={
            "grant_type":    "refresh_token",
            "client_id":     CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "refresh_token": refresh_token,
        }
    )
    if response.status_code == 200:
        tokens = response.json()
        save_tokens(tokens)
        return tokens["access_token"]
    return None

def do_oauth_flow():
    auth_code = None

    class OAuthHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            nonlocal auth_code
            params = parse_qs(urlparse(self.path).query)
            if "code" in params:
                auth_code = params["code"][0]
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"<h1>Erfolgreich! Du kannst dieses Fenster schliessen.</h1>")
            else:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"<h1>Kein Code erhalten.</h1>")

        def log_message(self, format, *args):
            pass

    auth_url = (
        f"https://my.hidrive.com/client/authorize"
        f"?client_id={CLIENT_ID}"
        f"&response_type=code"
        f"&scope=admin,rw"
        f"&redirect_uri={REDIRECT_URI}"
    )
    print("Öffne Browser zur Anmeldung...")
    webbrowser.open(auth_url)

    print("Warte auf Autorisierung...")
    server = HTTPServer(("localhost", PORT), OAuthHandler)
    server.handle_request()

    if not auth_code:
        print("Fehler: Kein Authorization Code erhalten.")
        exit(1)

    response = requests.post(
        "https://my.hidrive.com/oauth2/token",
        data={
            "grant_type":    "authorization_code",
            "client_id":     CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "code":          auth_code,
            "redirect_uri":  REDIRECT_URI,
        }
    )

    if response.status_code != 200:
        print(f"Fehler beim Token-Abruf: {response.status_code} {response.text}")
        exit(1)

    tokens = response.json()
    save_tokens(tokens)
    return tokens["access_token"]

# ── Token laden oder neu anmelden ────────────────────────────────
tokens = load_tokens()

if tokens and "refresh_token" in tokens:
    print("Versuche Token zu erneuern...")
    access_token = refresh_access_token(tokens["refresh_token"])
    if not access_token:
        print("Token abgelaufen, neu anmelden...")
        access_token = do_oauth_flow()
else:
    access_token = do_oauth_flow()

print("Access Token bereit!")

# ── Rekursive Dateiliste ──────────────────────────────────────────
stats = {"dirs": 0, "files": 0}

def list_all_files(access_token, path):
    response = requests.get(
        "https://api.hidrive.strato.com/2.1/dir",
        params={
            "path":   path,
            "fields": "members.name,members.type,members.size,members.mtime,members.chash,members.path"
        },
        headers={"Authorization": f"Bearer {access_token}"}
    )

    if response.status_code != 200:
        print(f"\nFehler bei {path}: {response.status_code} {response.text}")
        return []

    results = []
    for eintrag in response.json().get("members", []):
        typ        = eintrag.get("type", "?")
        entry_path = unquote(eintrag.get("path", "?"))

        if typ == "dir":
            stats["dirs"] += 1
            print(f"\r  Ordner: {stats['dirs']:>4}  |  Dateien: {stats['files']:>6}  |  {entry_path[-60:]:<60}", end="", flush=True)
            results.extend(list_all_files(access_token, entry_path))
        else:
            stats["files"] += 1
            print(f"\r  Ordner: {stats['dirs']:>4}  |  Dateien: {stats['files']:>6}  |  {entry_path[-60:]:<60}", end="", flush=True)
            results.append(eintrag)

    return results

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--path",
        type=str,
        default="Eigene Bilder",
        help="Pfad zum Verzeichnis auf HiDrive (z.B. 'Eigene Bilder'), "
    )

    parser.add_argument(
        "--csv",
        type=str,
        default="hidrive.csv",
        help="Name der CSV-Ausgabedatei (Standard: hidrive.csv)"
    )
    args = parser.parse_args()
    directory  = args.path
    csv_output = args.csv

    print("\nLade alle Dateien rekursiv...\n")
    alle_dateien = list_all_files(access_token, f"/users/{USERNAME}/{directory}")

    # ── Ergebnis ausgeben ─────────────────────────────────────────────
    print(f"\n\n{'Pfad':<80} {'Größe':>12}  {'Hash'}")
    print("-" * 120)
    for eintrag in alle_dateien:
        path  = unquote(eintrag.get("path", "?"))
        size  = f"{eintrag.get('size', 0):,} Bytes"
        chash = eintrag.get("chash", "-")
        mTime = eintrag.get("mtime", "-")
        print(f"{path:<80} {size:>12}  {mTime} {chash}")

    print(f"\nGesamt: {stats['files']} Dateien in {stats['dirs']} Ordnern")

    # ── Ergebnis als CSV speichern ────────────────────────────────────
    CSV_FILE = csv_output

    with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Pfad", "Name", "Größe (Bytes)", "Geändert", "Hash"])

        for eintrag in alle_dateien:
            path  = unquote(eintrag.get("path", "?"))
            name  = unquote(eintrag.get("name", "?"))
            size  = eintrag.get("size", 0)
            mtime = eintrag.get("mtime", "")
            chash = eintrag.get("chash", "")

            # Unix-Timestamp in lesbares Datum umwandeln (robust gegen ms/ms-strings und Ausreißer)
            if mtime:
                try:
                    ts = int(mtime)
                except Exception:
                    # falls kein Integer, leer lassen
                    mtime = ""
                else:
                    # Erkennen, ob Timestamp in Millisekunden vorliegt (typisch 13 Stellen)
                    if ts > 10**11:
                        ts = ts / 1000.0
                    try:
                        mtime = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
                    except (OSError, OverflowError, ValueError):
                        try:
                            # Fallback auf UTC-Konvertierung
                            mtime = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
                        except Exception:
                            # Wenn alles fehlschlägt, leer lassen
                            mtime = ""

            writer.writerow([path, name, size, mtime, chash])

    print(f"\nGesamt: {stats['files']} Dateien in {stats['dirs']} Ordnern")
    print(f"CSV gespeichert: {CSV_FILE}")