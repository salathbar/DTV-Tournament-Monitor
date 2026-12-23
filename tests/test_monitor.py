import json
from datetime import datetime
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from pypdf import PdfReader
from pydantic import ValidationError
from dtv_monitor import app, config, source, output

NOW = datetime(2027, 1, 1)
EVENT = json.loads(Path(__file__).with_name("event.json").read_text())
CAT = {k: [dict(id=i, label=v) for i, v in rows] for k, rows in zip(source.KEYS, [
    [(103,"Paar")], [(106,"Standard"), (206,"Latein")], [(207,"C")],
    [(1104,"Hauptgruppe"), (1204,"Hauptgruppe II")]])}


@pytest.fixture
def cfg(tmp_path):
    c = config.load(Path("config.example.yaml"))
    c.storage.directory = tmp_path
    return c


def page(events):
    return dict(page=0, pageCount=1, overallCount=len(events), lastPage=True, events=events)


def args(**kwargs):
    return SimpleNamespace(validate_config=False, query=None, report=None, dry_run=kwargs.get("dry", True))


def test_config(cfg):
    cfg.reports[0].queries.append("missing")
    with pytest.raises(ValidationError):
        config.Config.model_validate(cfg.model_dump(by_alias=True))
    with pytest.raises(ValueError):
        source.resolve(cfg.queries[0].competitions[0], "Unknown", CAT)


def test_run(cfg, tmp_path, monkeypatch):
    calls = []
    def handler(req):
        if req.method == "GET":
            return httpx.Response(200, json={"tags": CAT})
        body = json.loads(req.content)
        calls.append(body)
        filters = body["tagFilters"][0]
        if filters[3] == [206]:
            events = [dict(EVENT, id=22, title="Latein", items=[dict(EVENT["items"][0], id=88, title="Lat")])]
        elif filters[-1] == [1204]:
            events = [dict(EVENT, items=[dict(EVENT["items"][1], id=4, title="Hgr II C Std")])]
        else:
            events = [EVENT]
        return httpx.Response(200, json=page(events))
    sent = Mock()
    monkeypatch.setattr(output, "send", sent)
    cfg.queries[0].competitions.append(cfg.queries[0].competitions[0])
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert app.run(cfg, args(), client, NOW) == 0
    assert len(calls) == 4 and calls[0]["dateTo"] == "2027-03-31"
    assert calls[0]["tagFilters"][0][2:] == [[103],[106],[207],[1104]]
    sent.assert_not_called()
    report = next(tmp_path.rglob("standard_only/report.pdf"))
    text = PdfReader(report).pages[0].extract_text()
    assert "Köln" in text and "Hgr II" in text and "Fremdklasse" not in text and "Latein" not in text
    data = json.loads(next(tmp_path.rglob("complete/events.json")).read_text())
    assert len(data["events"]) == 2 and len(data["events"][0]["items"]) == 3
    assert data["events"][0]["matched_queries"] == ["standard"]
    msg = output.message(data, {"x.pdf": report.read_bytes(), "x.json": b"{}"}, "a@example.org", "b@example.org")
    assert [a.get_content_type() for a in msg.iter_attachments()] == ["application/pdf","application/json"]
    assert str(msg["To"]) == "b@example.org"


def test_pages(monkeypatch):
    pages = [dict(page([EVENT]), overallCount=2, pageCount=2, lastPage=False),
             dict(page([dict(EVENT,id=20)]), page=1, overallCount=2, pageCount=2)]
    monkeypatch.setattr(source, "request", Mock(side_effect=pages))
    found = source.search(None, (103,106,207,1104), NOW.date(), NOW.date())
    assert len(found) == 2
    parts = {"a":found, "b":{10:found[10]}}
    assert set(source.aggregate(parts,"AND")) == {10}
    assert len(source.aggregate(parts)[10].items) == 2
    monkeypatch.setattr(source, "request", Mock(side_effect=[pages[0],page([])]))
    with pytest.raises(ValueError):
        source.search(None, (), NOW.date(), NOW.date())


def test_timeout(monkeypatch):
    monkeypatch.setattr(source, "sleep", lambda _: None)
    client = Mock()
    client.request.side_effect = httpx.ReadTimeout("test")
    with pytest.raises(httpx.ReadTimeout):
        source.tags(client)
    assert client.request.call_count == 3


def test_partial(cfg, monkeypatch):
    monkeypatch.setattr(source, "tags", lambda _: CAT)
    monkeypatch.setattr(source, "search", Mock(side_effect=[{10:source.Event.model_validate(EVENT)}]*2+[ValueError()]))
    send = Mock()
    monkeypatch.setattr(output, "send", send)
    assert app.run(cfg, args(dry=False), None, NOW) == 1
    assert [c.args[1] for c in send.call_args_list] == ["person3@example.com"]


def test_empty_changes(cfg, monkeypatch, tmp_path):
    sent = Mock()
    monkeypatch.setattr(output, "send", sent)
    r = cfg.reports[0]
    r.send_only_on_changes = True
    data = dict(name=r.name, queries=[], events=[], date="2027-01-01")
    for day in range(2):
        app.deliver(cfg,r,data,tmp_path,False)
        data["date"] = "2027-01-02"
    assert sent.call_count == 2
    app.deliver(cfg,cfg.reports[1],data,tmp_path,False)
    assert sent.call_count == 2


def test_smtp(cfg, monkeypatch):
    from unittest.mock import MagicMock
    smtp = MagicMock()
    monkeypatch.setattr(output.smtplib, "SMTP", smtp)
    monkeypatch.setenv("SMTP_USER", "demo")
    monkeypatch.setenv("SMTP_PASSWORD", "test")
    output.send(cfg.smtp, "test@example.org", dict(name="Test", date="2027-01-01", queries=[], events=[]), {})
    conn = smtp.return_value.__enter__.return_value
    conn.starttls.assert_called_once()
    conn.login.assert_called_once_with("demo", "test")
    conn.send_message.assert_called_once()


def test_cleanup(cfg, tmp_path):
    import os
    folder = tmp_path / "runs" / "20200101-123456-000000"
    app.write(folder / "complete" / "report.pdf", b"test")
    app.write(folder / "notes", b"keep")
    os.utime(folder, (1,1))
    app.cleanup(cfg.storage)
    assert not (folder / "complete").exists()
    assert (folder / "notes").exists()


def test_failed_send_retries_only_failed_recipient(cfg, monkeypatch, tmp_path):
    send = Mock(side_effect=[OSError(), None, None])
    monkeypatch.setattr(output, "send", send)
    r = cfg.reports[0]
    r.send_only_on_changes = True
    data = dict(name=r.name, queries=[], events=[], date="2027-01-01")
    assert not app.deliver(cfg,r,data,tmp_path,False)
    assert app.deliver(cfg,r,data,tmp_path,False)
    assert [c.args[1] for c in send.call_args_list] == [*r.recipients,r.recipients[0]]
