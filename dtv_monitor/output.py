"""Erstellt PDF und E-Mail aus denselben Berichtsdaten und versendet über TLS."""

from datetime import datetime
from email.message import EmailMessage
from html import escape
from io import BytesIO
import os
import smtplib
import ssl
from jinja2 import Template
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer


def fmt(value, time=False):
    if not value:
        return "offen"
    return datetime.fromisoformat(value).strftime("%d.%m.%Y %H:%M" if time else "%d.%m.%Y")


def summary(data):
    """Zeigt bei kombinierten Berichten den Zeitraum jeder einzelnen Suche."""
    lines = [data["name"], "Abfrage vom " + fmt(data["date"]),
             f'{len(data["events"])} Veranstaltungen · {sum(len(e["items"]) for e in data["events"])} Turniere']
    for q in data["queries"]:
        lines.append(f'{q["name"]} ({fmt(data["date"])} bis {fmt(q["end"])})')
        lines.append((" UND " if q["operator"] == "AND" else " ODER ").join(q["classes"]))
    return lines


def pdf(data):
    """Erzeugt das PDF im Speicher für lokale Ablage und E-Mail-Anhang."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=42, rightMargin=42,
                            topMargin=46, bottomMargin=48, title=data["name"])
    navy, teal = "#18324B", "#00695D"
    def p(value, size=10, color=navy, bold=False):
        style = ParagraphStyle("text", fontName="Helvetica-Bold" if bold else "Helvetica",
                               fontSize=size, leading=size+4, textColor=color, spaceAfter=3)
        return Paragraph(escape(value), style)

    lines = summary(data)
    story = [p(lines[0], 20, navy, True), p(lines[1]), p(lines[2], 13, teal, True)]
    story.extend(p(line, 9) for line in lines[3:])
    for e in data["events"]:
        dates = fmt(e["dateFrom"])
        if e.get("dateTo") and e["dateTo"] != e["dateFrom"]:
            dates += " – " + fmt(e["dateTo"])
        header = [p(dates, 10, teal, True), p(e["title"], 13, navy, True)]
        for keys in [("organizer",), ("place", "address1", "zipCode", "city")]:
            line = " · ".join(e[k] for k in keys if e.get(k))
            if line:
                header.append(p(line))
        if e.get("registrationTo"):
            header.append(p("Meldeschluss " + fmt(e["registrationTo"], True)))
        url = e.get("url") or e.get("website") or ""
        if url.startswith(("https://", "http://")):
            header.append(Paragraph(f'<a href="{escape(url)}" color="{teal}"><u>Webseite</u></a>'))
        rows = [[header, ""], [p("Start", 9, "white"), p("Turnier", 9, "white")]]
        for i in e["items"]:
            rows.append([p(fmt(i.get("start"), True)), p(i["title"] + (" (abgesagt)" if i["canceled"] else ""))])
        # Bei Seitenumbrüchen Veranstaltung und Spaltenüberschriften wiederholen.
        table = Table(rows, colWidths=[145, doc.width-157], repeatRows=2)
        table.setStyle(TableStyle([("SPAN",(0,0),(1,0)), ("BACKGROUND",(0,1),(-1,1),navy),
                                   ("ROWBACKGROUNDS",(0,2),(-1,-1),["#EFF5F6","white"]),
                                   ("VALIGN",(0,0),(-1,-1),"TOP")]))
        story.extend([Spacer(1,12), table])

    def footer(canvas, document):
        canvas.setFont("Helvetica", 9)
        canvas.drawString(48, 25, "DTV Tournament Monitor   /   " + fmt(data["date"]))
        canvas.drawRightString(A4[0]-48, 25, f"Seite {document.page}")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


def message(data, files, sender, recipient):
    """Erstellt eine separate Nachricht, damit andere Empfänger privat bleiben."""
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, recipient, data["name"]
    lines = summary(data)
    for event in data["events"]:
        lines.append(fmt(event["dateFrom"]) + " · " + event["title"])
    msg.set_content("\n".join(lines))
    template = Template('<h2>{{ lines[0]|e }}</h2>{% for line in lines[1:] %}<p>{{ line|e }}</p>{% endfor %}')
    msg.add_alternative(template.render(lines=lines), subtype="html")
    for filename, content in files.items():
        msg.add_attachment(content, maintype="application", subtype=filename.split(".")[-1], filename=filename)
    return msg


def send(settings, recipient, data, files):
    user, password = os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"]
    msg = message(data, files, settings.sender or user, recipient)
    context = ssl.create_default_context()
    # Ohne STARTTLS beginnt die Verbindung direkt mit TLS.
    factory = smtplib.SMTP if settings.starttls else smtplib.SMTP_SSL
    with factory(settings.host, settings.port, timeout=30, **({} if settings.starttls else {"context": context})) as smtp:
        if settings.starttls:
            smtp.starttls(context=context)
        smtp.login(user, password)
        smtp.send_message(msg)
