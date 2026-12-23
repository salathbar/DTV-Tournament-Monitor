# Öffentliche DTV-Turniersuche

Stand der Untersuchung vom 22.12.2026. Grundlage sind die [Turnierdatenbank](https://www.tanzsport.de/de/sportwelt/standard-und-latein/turnierdatenbank), das [Suchskript](https://www.tanzsport.de/bundles/contaodtvapi/events/search.js?v=80484636) und die manuellen HTTP-Abfragen aus der Planungsphase. Die [ESV-Schnittstelle](https://tanzsport.github.io/esv-docs/api/1.2/api-dtv/index.html) ist ein separater Dienst.

## Aufrufe

Die HTML-Seite lädt eine JavaScript-Anwendung. Diese verwendet https://event.api.tanzsport.de als Basis. Direkte HTTP-Aufrufe der Tags und der Suche funktionierten ohne Anmeldung oder Browser. Es liegt keine bestätigte Freigabe für regelmäßige automatisierte Nutzung oder Weitergabe vor. Vor dem Regelbetrieb die Nutzungsbedingungen mit dem DTV klären. Keine zugesicherte Schnittstellenstabilität oder bekannte Abrufquote. Die Anwendung fragt seriell ab, respektiert HTTP 429 als Fehler und versucht ausschließlich Transportfehler sowie 502/503/504 maximal dreimal.

- GET /events/tags?filter=103&filter=503&filter=1203&filter=1303 liefert unter tags Kategorien mit id, label und shortLabel.
- POST /events/search mit Content-Type application/json liefert JSON.
- POST /events/search/pdf ist im Skript als Blob-Abruf enthalten. Der Download wurde nicht verifiziert. Der Monitor erzeugt PDFs lokal.

Beispiel der geprüften Kombinationssuche:

```json
{
  "dateFrom":"2026-12-22",
  "dateTo":"2027-03-21",
  "tagFilters":[
    [[103,503,1203,1303],[],[103],[106],[207],[1104]],
    [[103,503,1203,1303],[],[103],[106],[207],[1204]]
  ],
  "federations":[],
  "conjunction":true,
  "allItems":false,
  "page":0
}
```

Jede Zeile enthält die Grundfilter, Turnierformen, Wettbewerbsart, Turnierart, Leistungsklasse und Altersklasse. Die letzten vier Positionen werden über WETTBEWERBSART, TURNIERARTEN, LEISTUNGSKLASSEN und ALTERSKLASSEN aufgelöst. Die beobachteten IDs waren Paar 103, Mannschaft 503, Solo 1203, Synchro Duo 1303, Standard 106, Latein 206, C 207, Hauptgruppe 1104 und Hauptgruppe II 1204. Die Anwendung liest die Bezeichnungen einmal je Lauf. Die Webseite unterstützt auch zipCodeNear, zipCodeDistance und federations. Der Monitor sucht bundesweit.

UND (conjunction true) ergab acht Veranstaltungen, ODER (false) 21 auf drei Seiten mit 10, 10 und einem Treffer. page beginnt bei 0. pageCount, overallCount und lastPage dienen zur Vollständigkeitsprüfung. Für beliebig viele Klassen kombiniert der Monitor einzelne Filterzeilen lokal über events[].id. Dieses Verfahren kann mehr Aufrufe benötigen. Ein Live-Abgleich dieser Implementierung steht aus.

## Daten und Grenzen

events enthält unter anderem id, externalId, title, dateFrom, dateTo, organizer, place, address1, zipCode, city, website, url, registrationTo und items. Einzelturniere enthalten id, externalId, title, start, matches und canceled. Klassennamen stehen als Kurztext in title. Der Monitor übernimmt den Originaltext. Nur matches=true wird berücksichtigt. Die Veranstaltung 1005401 enthielt vier verschiedene Einzel-IDs für zwei Klassen an zwei Tagen. Deshalb wird innerhalb jeder Veranstaltung über die Einzel-ID dedupliziert. Die dauerhafte Stabilität der IDs ist unbekannt.

Ein fehlender Treffer ist kein Absagenachweis. Ausschließlich ein positives canceled-Feld markiert eine Absage. Ein leerer Erfolg benötigt eine konsistente Antwort mit overallCount 0 und leerer Liste. Abweichende Formate werden als Fehler behandelt. Direkte Veranstaltungslinks können fehlen.
