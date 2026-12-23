# DTV Tournament Monitor

Ein Aufruf verarbeitet die konfigurierten bundesweiten Suchen einmal. Der Nutzer verwaltet Python, virtuelle Umgebung, Abhängigkeiten und Cron. Details zur öffentlichen Schnittstelle und den offenen Nutzungsbedingungen stehen in [der Analyse](docs/dtv-api-analysis.md).

## Hilfe mit einem KI-Chatbot

Du kannst diese gesamte README in Gemini, Claude oder ChatGPT einfügen. Als Einstieg genügt etwa „Hilf mir Schritt für Schritt bei der Einrichtung.“ Lass Passwörter, den Inhalt der `.env` und echte Empfängerlisten aus dem Chat heraus.

**Hinweis für KI-Assistenten**

Wenn der Nutzer nur diese README einfügt, frage zuerst, wobei er Hilfe braucht. Biete die Einrichtung unter Linux, das Erstellen der `config.yaml`, den E-Mail-Versand, die Cron-Einrichtung und die Fehlerdiagnose zur Auswahl an. Hat der Nutzer sein Ziel bereits genannt, beginne direkt damit.

Gehe schrittweise vor und erkläre, woran der Nutzer den Erfolg eines Schritts erkennt. Verwende die Kopiervorlage weiter unten nur, wenn der Nutzer eine YAML-Datei erstellen oder ändern möchte. Halte dich an die dokumentierten Funktionen und Parameter. Frage bei Unklarheiten nach und fordere niemals Passwörter oder andere Zugangsdaten an. Verwende für Tests `--dry-run` und weise vor einem regulären Aufruf auf den echten E-Mail-Versand hin.

## Einrichtung unter Linux

Vorausgesetzt werden Python ab 3.12 und Systemzeitzonendaten. Eine virtuelle Umgebung ist empfohlen und optional. Die Anwendung verwendet den Python-Interpreter, mit dem du sie startest.

### Virtuelle Umgebung einrichten

Führe diese Befehle einmalig im Projektverzeichnis mit Bash aus.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -c "import sys; print(sys.executable)"
```

Der letzte Befehl sollte einen Pfad mit `.venv/bin/python` ausgeben. Mit `python -m pip` installierst du Pakete für genau diesen Interpreter.

### Aktivieren und deaktivieren

In jeder neuen Shell kannst du die vorhandene Umgebung im Projektverzeichnis wieder aktivieren. Der Hilfeaufruf funktioniert ohne Konfiguration und ohne Netzwerkzugriff.

```bash
source .venv/bin/activate
python main.py --help
deactivate
```

`deactivate` beendet die Aktivierung in der aktuellen Shell. Die Umgebung und ihre Pakete bleiben erhalten. Separat exportierte SMTP-Zugangsdaten bleiben ebenfalls in der Shell verfügbar.

Auch ohne Aktivierung kannst du die venv direkt verwenden, etwa für Cron.

```bash
.venv/bin/python main.py --help
```

### Betrieb ohne venv

Wenn deine Python-Installation Benutzerpakete zulässt, kannst du außerhalb einer venv `python3 -m pip install --user -r requirements.txt` verwenden. Bei einer vom Betriebssystem verwalteten Python-Installation kann dieser Schritt gesperrt sein. Verwende dann die venv. Für alle folgenden Aufrufe steht `python` für den gewählten Interpreter, also bei Bedarf `python3` oder `.venv/bin/python`.

### Konfiguration vorbereiten

```bash
umask 077
cp -n config.example.yaml config.yaml
cp -n .env.example .env
chmod 600 .env config.yaml
```

Beispieladressen und SMTP-Server in config.yaml ersetzen. Für den Versand SMTP_USER und SMTP_PASSWORD über die Umgebung setzen. Alternativ die eigene geschützte .env mit gültigen, bei Bedarf in einfache Anführungszeichen gesetzten Shell-Zuweisungen befüllen. Nur vertrauenswürdige eigene Dateien laden. Die Anwendung lädt keine Shell-Datei selbst.

```bash
python main.py --validate-config
python main.py --dry-run
python main.py --query standard
python main.py --config config.yaml --report complete --dry-run
```

Diese Befehle kontaktieren den DTV. Die Validierung prüft YAML, Verweise und aktuelle Filterbezeichnungen. Der Dry-Run schreibt lokale Ergebnisse ohne Versand oder Änderung des Versandstands. Eine einzelne Query erzeugt ausschließlich query.json. Alle Optionen funktionieren auch mit python -m dtv_monitor.

**Der reguläre Aufruf versendet echte E-Mails.** Erst nach Prüfung der Empfänger und Berichte starten.

```bash
set -a
source ./.env
set +a
python main.py
```

## Konfiguration

Du kannst die [Beispieldatei](config.example.yaml) selbst anpassen oder dir eine Datei im Chat erstellen lassen.

### config.yaml mit Gemini, Claude oder einem anderen Chatbot erstellen

Kopiere den Abschnitt von **BEGINN KOPIERVORLAGE** bis **ENDE KOPIERVORLAGE** in den Chat. Alternativ kannst du die gesamte README einfügen und dazuschreiben „Verwende die Kopiervorlage für meine config.yaml“. Ergänze deine Wünsche in eigenen Worten. Der kurze Abschnitt funktioniert als reiner Text ohne Dateiupload und ohne Zugriff auf das Projekt.

**Datenschutz:** Verwende im Chat Beispieladressen und ersetze sie erst lokal. Behalte Passwörter, Benutzernamen, die Datei `.env` und echte Verteilerlisten für dich.

#### BEGINN KOPIERVORLAGE

Erstelle mir eine vollständige `config.yaml` für den DTV Tournament Monitor. Frage zuerst nach meinen Suchwünschen und Berichten, falls ich sie noch nicht beschrieben habe. Die Beispiele unten zeigen nur das Format. Kläre offene fachliche Fragen gesammelt in einfacher Sprache. Frage niemals nach Zugangsdaten. Verwende für Personen Platzhalter wie `person1@example.com` und für unbekannte SMTP-Daten die Beispielwerte. Gib anschließend nur einen YAML-Codeblock aus, ohne Auslassungen oder zusätzliche Schlüssel.

**Meine Wünsche** (frei ausfüllen oder im Gespräch klären)

- Welche Startgruppen, Leistungsklassen, Disziplinen und Wettbewerbsarten suche ich?
- Welche Klassen müssen bei derselben Veranstaltung angeboten werden und wo genügt eine davon?
- Wie viele Tage soll jede Suche abdecken?
- Welche Suchen gehören in welchen Bericht? Wer bekommt welchen Bericht? Verwende Kürzel für die Personen.
- Welche Anhänge wünsche ich je Bericht? Soll er bei null Treffern verschickt werden? Soll er nur bei Änderungen verschickt werden?

**Verbindliche Regeln für die Datei**

Verwende genau eine YAML-Struktur mit zwei Leerzeichen pro Ebene, keine Tabs und keine doppelten Schlüssel. Schreibe Zahlen als ganze Zahlen, Schalter als `true` oder `false` und Texte möglichst in Anführungszeichen. Alle Listen müssen mindestens einen Eintrag haben. Verwende ausschließlich die folgenden Felder.

| Abschnitt | Pflicht | Aufbau und Defaults |
|---|---|---|
| `general` | nein | Alle Felder optional. `timezone` ist eine gültige IANA-Zeitzone, Default `Europe/Berlin`. `default_search_days` ist eine positive Zahl, Default 90 einschließlich heute. `default_competition_type` hat den Default `Paar`. |
| `queries` | ja | Liste von Suchen. Pro Suche sind `id`, `name`, `operator` und `competitions` Pflicht. Optional überschreibt `search_days` den Zeitraum für diese Suche. |
| `queries[].competitions` | ja | Liste von Klassen. Jeder Eintrag braucht `group` (Startgruppe), `class` (Leistungsklasse) und `discipline` (Disziplin). Optional überschreibt `competition_type` die Wettbewerbsart für diesen Eintrag. |
| `reports` | ja | Liste von Berichten. Pro Bericht sind `id`, `name`, `queries` (Liste vorhandener Such-IDs ohne Wiederholung), `recipients` (Liste von E-Mail-Adressen) und `send_if_empty` (Versand bei null Treffern) Pflicht. Optional sind `send_only_on_changes` (Default `false`) und `attachments`. |
| `reports[].attachments` | nein | Objekt mit optionalen Schaltern `pdf` (Default `true`) und `json` (Default `false`). |
| `smtp` | ja | Objekt mit `host` und `port` (1 bis 65535). Optional sind `starttls` (Default `true`, bei `false` implizites TLS) und `sender` (Absenderadresse, sonst wird SMTP_USER verwendet). |
| `storage` | nein | Objekt mit optionalen Feldern `directory` (Default `./data`, relativ zur YAML-Datei) und `retention_days` (Default 90). |

- Alle Tageszahlen müssen größer als null sein. Texte dürfen nicht leer sein. IDs dürfen nur A–Z, a–z, 0–9, Unterstriche und Bindestriche enthalten. IDs und Namen müssen innerhalb ihrer jeweiligen Liste eindeutig sein.
- `operator` ist immer `AND` oder `OR`, auch bei nur einer Klasse. `AND` fordert alle Klassen bei derselben Veranstaltung, auch an verschiedenen Tagen. Bei `OR` genügt eine Klasse. Ein Bericht vereinigt die Treffer seiner Suchen. Für „A und B oder C“ erstelle eine AND-Suche für A und B sowie eine eigene Suche für C und verweise im Bericht auf beide IDs.
- Nutze exakte DTV-Bezeichnungen aus dem Feld `label` im [DTV-Filterkatalog](https://event.api.tanzsport.de/events/tags?filter=103&filter=503&filter=1203&filter=1303). `group` gehört zu ALTERSKLASSEN, `class` zu LEISTUNGSKLASSEN, `discipline` zu TURNIERARTEN und `competition_type` zu WETTBEWERBSART. Falls du den Katalog nicht öffnen kannst, frage bei unbekannten Bezeichnungen nach den genauen Labels. Erfinde keine Werte.
- Der Monitor sucht bundesweit. Den Ausführungszeitpunkt regelt Cron außerhalb der YAML-Datei. SMTP_USER und SMTP_PASSWORD gehören ausschließlich in die lokale Umgebung.

**Vollständiges Beispiel**

```yaml
general:
  timezone: Europe/Berlin
  default_search_days: 90
  default_competition_type: Paar

queries:
  - id: standard
    name: Doppelstart Standard
    operator: AND
    competitions:
      - {group: Hauptgruppe, class: C, discipline: Standard}
      - {group: Hauptgruppe II, class: C, discipline: Standard}
  - id: latein
    name: Lateinturniere
    search_days: 180
    operator: OR
    competitions:
      - {group: Hauptgruppe, class: C, discipline: Latein}
      - {group: Hauptgruppe II, class: C, discipline: Latein}

reports:
  - id: complete
    name: Gesamte Turnierübersicht
    queries: [standard, latein]
    recipients: [person1@example.com, person2@example.com]
    attachments: {pdf: true, json: true}
    send_if_empty: true
    send_only_on_changes: false
  - id: standard_only
    name: Turnierübersicht Standard
    queries: [standard]
    recipients: [person3@example.com]
    attachments: {pdf: true, json: false}
    send_if_empty: false

smtp:
  host: smtp.example.com
  port: 587
  starttls: true
  sender: monitor@example.com

storage:
  directory: ./data
  retention_days: 90
```

Prüfe vor der Ausgabe insbesondere, dass jeder Bericht ausschließlich die gewünschten Such-IDs und Empfänger enthält und alle Pflichtfelder gesetzt sind.

#### ENDE KOPIERVORLAGE

### Erzeugte Datei prüfen

Speichere nur den Inhalt des YAML-Codeblocks ohne die Begrenzungszeichen als `config.entwurf.yaml` im Projektverzeichnis. Damit bleibt eine vorhandene Konfiguration erhalten. Ersetze die Platzhalter lokal und prüfe die Datei mit dem Monitor.

```bash
python main.py --config config.entwurf.yaml --validate-config
python main.py --config config.entwurf.yaml --dry-run
```

Beide Aufrufe kontaktieren den DTV und versenden keine E-Mails. Die Validierung prüft keine SMTP-Anmeldung. Kontrolliere die Empfänger je Bericht in der Datei und die Treffer unter `data/runs/`. Übernimm den Entwurf erst danach als `config.yaml`. Bei Fehlermeldungen kannst du dem Chatbot die betroffene Stelle mit anonymisierten Daten zur Korrektur geben.

### Verhalten im Betrieb

- Gleiche Suchkombinationen im gleichen Zeitraum werden einmal geladen. Abgesagte Treffer bleiben sichtbar und zählen zur Klassenauswahl. Pro Veranstaltung erscheint jedes passende Einzelturnier einmal. `matched_queries` enthält die Such-IDs. Bei fehlerhaften Abfragen werden abhängige Berichte zurückgehalten.
- Empfänger erhalten separate Nachrichten. `send_only_on_changes` vergleicht pro Bericht und Empfänger die normalisierten Veranstaltungen einschließlich Suchzuordnung. Eine Datumsverschiebung allein löst keinen Versand aus. Eine unterdrückte leere Suche aktualisiert den Vergleichsstand. Versandfehler lassen den jeweiligen Stand unverändert.
- Beide SMTP-Varianten erfordern eine Anmeldung.
- storage.directory enthält runs mit Zeitstempel, Bericht-ID, events.json und optional report.pdf. Auch ohne JSON-Anhang bleibt der lokale Datenbestand erhalten. Reguläre Läufe bereinigen erzeugte Dateien nach retention_days. state hält nur die letzten Vergleichsprüfsummen dauerhaft. Für getrennte Konfigurationen getrennte Speicherverzeichnisse verwenden. Die Sperre gilt pro Speicherverzeichnis.
- Exit-Codes sind 0 für Erfolg, 1 für Laufzeit- oder Teilfehler, 2 für ungültige Argumente oder Konfiguration und 3 für parallelen Start. Logs gehen auf stderr.

## Cron

Cron verwendet die Zeitzone des Servers. Nach dem Verzeichniswechsel wählt der Pfad `.venv/bin/python` die virtuelle Umgebung direkt. Cron benötigt weder `activate` noch `deactivate`. Beispiel für sonntags 08 Uhr in einer Benutzer-Crontab mit eigener .env und Projekt unter /opt/dtv-monitor:

```cron
0 8 * * 0 cd /opt/dtv-monitor && (set -a && . ./.env && .venv/bin/python main.py) >> cron.log 2>&1
```

Für den Monatsersten den Zeitteil durch `0 8 1 * *` ersetzen. Mit `--report complete` einen einzelnen Bericht einplanen. Logrotation bei Bedarf unter Linux einrichten.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Die Tests verwenden synthetische Daten in tests/event.json, simuliertes HTTP und gemockten SMTP-Versand. Keine echten Zugangsdaten erforderlich.
