"""Übersetzt Suchkriterien in DTV-Filter und vereinigt vollständige Trefferlisten."""

from datetime import date, datetime
from time import sleep
import httpx
from pydantic import BaseModel, PositiveInt, StrictBool

BASE = "https://event.api.tanzsport.de/events/"
FILTERS = [103, 503, 1203, 1303]
KEYS = ("WETTBEWERBSART", "TURNIERARTEN", "LEISTUNGSKLASSEN", "ALTERSKLASSEN")


class Item(BaseModel):
    id: PositiveInt
    title: str
    start: datetime | None = None
    matches: StrictBool
    canceled: StrictBool


class Event(BaseModel):
    id: PositiveInt
    title: str
    dateFrom: date
    dateTo: date | None = None
    organizer: str | None = None
    place: str | None = None
    address1: str | None = None
    zipCode: str | None = None
    city: str | None = None
    registrationTo: datetime | None = None
    website: str | None = None
    url: str | None = None
    items: list[Item]


class Page(BaseModel):
    page: int
    pageCount: int
    overallCount: int
    lastPage: StrictBool
    events: list[Event]


def request(client, method, path, **kwargs):
    """Wiederholt Transportfehler und ausgewählte Serverfehler höchstens zweimal."""
    for attempt in range(3):
        try:
            response = client.request(method, BASE + path, **kwargs)
            if response.status_code not in (502, 503, 504) or attempt == 2:
                response.raise_for_status()
                return response.json()
        except httpx.TransportError:
            if attempt == 2:
                raise
        sleep(2 ** attempt)


def tags(client):
    return request(client, "GET", "tags", params={"filter": FILTERS})["tags"]


def resolve(c, default_type, catalog):
    """Löst die Bezeichnungen in der vom DTV erwarteten Reihenfolge auf."""
    values = (c.competition_type or default_type, c.discipline, c.level, c.group)
    ids = []
    for key, value in zip(KEYS, values):
        found = {int(t["id"]) for t in catalog[key] if value == t["label"]}
        if len(found) != 1:
            raise ValueError(f"{key}: unbekannter oder mehrdeutiger Wert {value}")
        ids.append(found.pop())
    return tuple(ids)


def search(client, ids, start, end):
    """Lädt alle Seiten einer Klasse und gibt Veranstaltungen nach DTV-ID zurück."""
    # Die leere zweite Liste lässt die Turnierform offen. Danach folgt je eine ID pro Filter.
    body = dict(dateFrom=str(start), dateTo=str(end), federations=[],
                tagFilters=[[FILTERS, [], *[[i] for i in ids]]],
                conjunction=False, allItems=False)
    events = {}
    number = 0
    while True:
        page = Page.model_validate(request(client, "POST", "search", json=dict(body, page=number)))
        if number == 0:
            total, pages = page.overallCount, max(1, page.pageCount)
        # Bei wechselnden Seitenzahlen oder Trefferzahlen ist die Vollständigkeit unklar.
        if (page.page != number or page.overallCount != total or max(1, page.pageCount) != pages
                or page.lastPage != (number == pages - 1) or (total and not page.events)):
            raise ValueError("Inkonsistente Seitendaten")
        for event in page.events:
            event.items = [i for i in event.items if i.matches]
            if not event.items or event.id in events:
                raise ValueError("Fehlende Treffer oder doppelte Veranstaltung")
            events[event.id] = event
        if page.lastPage:
            if len(events) != total:
                raise ValueError("Unvollständige Trefferliste")
            return events
        number += 1


def aggregate(results, operator="OR"):
    """Verknüpft Klassen oder Suchen über die Veranstaltungs-ID, auch über Tagesgrenzen hinweg."""
    combine = set.intersection if operator == "AND" else set.union
    chosen = combine(*(set(events) for events in results.values()))
    merged = {}
    for eid in chosen:
        items = {}
        for events in results.values():
            if eid in events:
                event = events[eid]
                # Gleiche Startklassen an verschiedenen Tagen haben eigene Turnier-IDs.
                for item in event.items:
                    if item.id in items and items[item.id] != item:
                        raise ValueError("Widersprüchliche Turnierdaten")
                    items[item.id] = item
        ordered = sorted(items.values(), key=lambda i: (str(i.start or "9999"), i.id))
        merged[eid] = event.model_copy(update={"items": ordered})
    return merged
