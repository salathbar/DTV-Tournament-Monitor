"""Steuert einen einzelnen Lauf von der Klassensuche bis zum Versand."""

import argparse
from datetime import datetime, timedelta
import fcntl
import hashlib
import json
import logging
import os
from pathlib import Path
import time
from zoneinfo import ZoneInfo
import httpx
from pydantic import ValidationError

from . import config, output, source

log = logging.getLogger("dtv")


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True).encode()


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Erst nach vollständigem Schreiben die bisherige Datei atomar ersetzen.
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(content)
    tmp.replace(path)


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def deliver(cfg, report, data, folder, dry):
    """Erzeugt lokale Dateien und verwaltet den Versandstand je Empfänger."""
    content = encode(data)
    write(folder / "events.json", content)
    files = {}
    if report.attachments.json_file:
        files[report.id + ".json"] = content
    if report.attachments.pdf:
        files[report.id + ".pdf"] = output.pdf(data)
        write(folder / "report.pdf", files[report.id + ".pdf"])
    log.info("%s: %d Veranstaltungen, %s", report.id, len(data["events"]), folder)
    if dry:
        return True
    # Nur die Treffer vergleichen, damit ein neues Abfragedatum keinen Versand auslöst.
    fingerprint = digest(data["events"])
    success = True
    for recipient in dict.fromkeys(report.recipients):
        path = cfg.storage.directory / "state" / report.id / (digest(recipient) + ".txt")
        try:
            if report.send_only_on_changes and path.exists() and path.read_text() == fingerprint:
                continue
            if data["events"] or report.send_if_empty:
                output.send(cfg.smtp, recipient, data, files)
            # Auch bewusst unterdrückte Leerstände zählen. Bei SMTP-Fehlern bleibt der alte Stand.
            write(path, fingerprint.encode())
        except Exception as exc:
            log.error("%s: Versand oder Speicherung fehlgeschlagen (%s)", report.id, type(exc).__name__)
            success = False
    return success


def run(cfg, args, client, now):
    """Verarbeitet unabhängige Berichte auch bei Ausfall einzelner Suchen."""
    root = cfg.storage.directory
    folder = root / "runs" / now.strftime("%Y%m%d-%H%M%S-%f")
    reports = [r for r in cfg.reports if not args.report or r.id == args.report]
    needed = {key for r in reports for key in r.queries}
    if args.query:
        needed = {args.query}
        reports = []
    catalog = source.tags(client)
    cache, results, info = {}, {}, {}
    failed = False
    start = now.date()
    for q in cfg.queries:
        if not args.validate_config and q.id not in needed:
            continue
        try:
            default = cfg.general.default_competition_type
            ids = [source.resolve(c, default, catalog) for c in q.competitions]
            if args.validate_config:
                continue
            # Heute zählt als erster Suchtag.
            end = start + timedelta(days=(q.search_days or cfg.general.default_search_days)-1)
            parts = {}
            for key in ids:
                if (key, end) not in cache:
                    # Bei Fehler bleibt None im Cache. Ein leeres dict ist ein gültiger Nulltreffer.
                    cache[key, end] = None
                    cache[key, end] = source.search(client, key, start, end)
                if cache[key, end] is None:
                    raise ValueError("Bereits fehlgeschlagene Suche")
                parts[key] = cache[key, end]
            results[q.id] = source.aggregate(parts, q.operator)
            info[q.id] = dict(id=q.id, name=q.name, end=str(end), operator=q.operator,
                              classes=[" ".join([c.competition_type or default, c.group, c.level, c.discipline])
                                       for c in q.competitions])
        except Exception as exc:
            failed = True
            log.error("Suche %s: %s", q.id, exc if type(exc) is ValueError else type(exc).__name__)
    if args.validate_config:
        if not failed:
            log.info("Konfiguration und DTV-Filter gültig")
        return 2 if failed else 0
    if args.query and not failed:
        write(folder / "query.json", encode([e.model_dump(mode="json") for e in sorted(results[args.query].values(), key=lambda e: (e.dateFrom, e.id))]))
        log.info("Suchergebnis in %s", folder)
    for r in reports:
        # Unvollständige Berichte dürfen den letzten Vergleichsstand nicht überschreiben.
        if not set(r.queries) <= results.keys():
            log.error("%s wegen unvollständiger Suche zurückgehalten", r.id)
            continue
        try:
            selected = {k: results[k] for k in r.queries}
            merged = source.aggregate(selected)
            events = [dict(e.model_dump(mode="json"), matched_queries=[k for k in selected if e.id in selected[k]])
                      for e in sorted(merged.values(), key=lambda e: (e.dateFrom, e.id))]
            data = dict(name=r.name, date=str(start), queries=[info[k] for k in selected], events=events)
            if not deliver(cfg, r, data, folder / r.id, args.dry_run):
                failed = True
        except Exception as exc:
            log.error("Bericht %s: %s", r.id, type(exc).__name__)
            failed = True
    return int(failed)


def cleanup(storage):
    """Entfernt nur bekannte Ausgabedateien alter Läufe und bewahrt den Versandstand."""
    cutoff = time.time() - storage.retention_days * 86400
    runs = storage.directory / "runs"
    for folder in runs.glob("????????-??????-??????"):
        if folder.is_symlink() or not folder.is_dir() or folder.stat().st_mtime >= cutoff:
            continue
        for sub in [folder, *(d for d in folder.iterdir() if d.is_dir() and not d.is_symlink())]:
            for name in ("events.json", "report.pdf", "query.json"):
                (sub / name).unlink(missing_ok=True)
            if sub != folder and not any(sub.iterdir()):
                sub.rmdir()
        if not any(folder.iterdir()):
            folder.rmdir()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("config.yaml"))
    parser.add_argument("--dry-run", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--validate-config", action="store_true")
    group.add_argument("--query")
    group.add_argument("--report")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    os.umask(0o077)
    try:
        cfg = config.load(args.config)
    except ValidationError as exc:
        for error in exc.errors(include_input=False):
            log.error("%s %s", error["loc"], error["msg"])
        return 2
    except Exception as exc:
        log.error("Konfiguration nicht lesbar: %s", type(exc).__name__)
        return 2
    if args.query is not None and args.query not in {q.id for q in cfg.queries}:
        parser.error("Unbekannte Such-ID")
    if args.report is not None and args.report not in {r.id for r in cfg.reports}:
        parser.error("Unbekannter Bericht")
    try:
        cfg.storage.directory.mkdir(parents=True, exist_ok=True)
        with (cfg.storage.directory / ".lock").open("a") as lock, httpx.Client(timeout=25) as client:
            # Überlappende Cronjobs mit demselben Speicherverzeichnis sofort abweisen.
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = run(cfg, args, client, datetime.now(ZoneInfo(cfg.general.timezone)))
            if not (args.validate_config or args.dry_run or args.query):
                cleanup(cfg.storage)
            return result
    except BlockingIOError:
        log.error("Eine Instanz läuft bereits")
        return 3
    except Exception as exc:
        log.error("Durchlauf fehlgeschlagen: %s", type(exc).__name__)
        return 1
