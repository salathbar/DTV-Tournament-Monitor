"""Validiert die YAML-Konfiguration und löst lokale Speicherpfade auf."""

from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo
import yaml
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StringConstraints, model_validator

Id = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]+$")]
Email = Annotated[str, StringConstraints(pattern=r"^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$")]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_min_length=1)


class General(Model):
    timezone: str = "Europe/Berlin"
    default_search_days: PositiveInt = 90
    default_competition_type: str = "Paar"


class Competition(Model):
    group: str
    # In YAML heißt das Feld „class“, in Python ist class ein Schlüsselwort.
    level: str = Field(alias="class")
    discipline: str
    competition_type: str | None = None


class Query(Model):
    id: Id
    name: str
    operator: Literal["AND", "OR"]
    search_days: PositiveInt | None = None
    competitions: list[Competition] = Field(min_length=1)


class Attachments(Model):
    pdf: bool = True
    json_file: bool = Field(False, alias="json")


class Report(Model):
    id: Id
    name: str
    queries: list[Id] = Field(min_length=1)
    recipients: list[Email] = Field(min_length=1)
    attachments: Attachments = Attachments()
    send_if_empty: bool
    send_only_on_changes: bool = False


class SMTP(Model):
    host: str
    port: int = Field(ge=1, le=65535)
    starttls: bool = True
    sender: Email | None = None


class Storage(Model):
    directory: Path = Path("data")
    retention_days: PositiveInt = 90


class Config(Model):
    general: General = General()
    queries: list[Query] = Field(min_length=1)
    reports: list[Report] = Field(min_length=1)
    smtp: SMTP
    storage: Storage = Storage()

    @model_validator(mode="after")
    def check(self):
        """Prüft Zeitzone, eindeutige Namen und IDs sowie die Verweise der Berichte."""
        ZoneInfo(self.general.timezone)
        for entries in (self.queries, self.reports):
            if len({e.id for e in entries}) != len(entries) or len({e.name for e in entries}) != len(entries):
                raise ValueError("IDs und Namen müssen eindeutig sein")
        for r in self.reports:
            if set(r.queries) - {q.id for q in self.queries} or len(set(r.queries)) != len(r.queries):
                raise ValueError(f"{r.id}: unbekannte oder doppelte Such-ID")
        return self


def load(path):
    config = Config.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    # Relative Pfade bleiben auch bei einem anderen Arbeitsverzeichnis des Cronjobs stabil.
    config.storage.directory = path.resolve().parent / config.storage.directory
    return config
