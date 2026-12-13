#!/usr/bin/env python3
"""Hämtar träffarna från Google-bladet och skriver seniorvandring.ics.
Körs automatiskt av GitHub Actions. Lokalt: python make_ics.py [--file blad.csv]"""
import csv, io, re, sys, urllib.request
from datetime import datetime, timedelta

SHEET_ID = "1_Avk9SnPo9cyQIpj13VoQ5OA0rE7WbG0c8LAEPrLpbY"
YEAR = 2027                 # används när datumet i bladet saknar år
DURATION_H = 2              # hur långt kalenderpasset är
OUT = "seniorvandring.ics"
MON = ["jan","feb","mar","apr","maj","jun","jul","aug","sep","okt","nov","dec"]

def get_csv():
    if "--file" in sys.argv:
        return open(sys.argv[sys.argv.index("--file") + 1], encoding="utf-8").read()
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv"
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read().decode("utf-8")

def events(text):
    rows = list(csv.reader(io.StringIO(text)))
    h = [c.strip().lower() for c in rows[0]]
    def ix(*names):
        for i, c in enumerate(h):
            if any(c.startswith(n) for n in names): return i
        return -1
    I = dict(d=ix("datum"), t=ix("tidpunkt"), p=ix("samling"), e=ix("tempo"),
             b=ix("kort beskrivning", "beskrivning"), k=ix("planerad längd", "längd"),
             a=ix("ansvarig"), v=ix("visa på webben", "visa på webb", "webb"))
    g = lambda r, i: r[i].strip() if 0 <= i < len(r) else ""
    out = []
    for r in rows[1:]:
        m = re.search(r"(\d{1,2})\s+([a-zåäö]+)\.?\s*(\d{4})?", g(r, I["d"]), re.I)
        if not m or re.fullmatch(r"(nej|no)", g(r, I["v"]), re.I): continue
        mi = MON.index(m.group(2)[:3].lower()) if m.group(2)[:3].lower() in MON else -1
        if mi < 0: continue
        t = re.search(r"(\d{1,2})(?:[.:](\d{2}))?", g(r, I["t"]))
        hh, mm = (int(t.group(1)), int(t.group(2) or 0)) if t else (10, 0)
        start = datetime(int(m.group(3) or YEAR), mi + 1, int(m.group(1)), hh, mm)
        try: km = float(g(r, I["k"]).replace(",", "."))
        except ValueError: km = 0
        desc = []
        if g(r, I["b"]): desc.append(g(r, I["b"]))
        if g(r, I["e"]): desc.append("Takt: " + g(r, I["e"]))
        if km > 0: desc.append("Planerad sträcka ca " + str(km).replace(".", ",").rstrip("0").rstrip(",") + " km")
        if g(r, I["a"]): desc.append("Ansvarig: " + g(r, I["a"]))
        out.append(dict(start=start, place=g(r, I["p"]).replace("Pressbyån", "Pressbyrån"), desc="\n".join(desc)))
    return sorted(out, key=lambda e: e["start"])

esc = lambda s: s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
def fold_line(line):
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode("utf-8")) > (74 if not out else 73):
            out.append(cur); cur = ch
        else: cur += ch
    out.append(cur)
    return "\r\n ".join(out)

TZ = ("BEGIN:VTIMEZONE\r\nTZID:Europe/Stockholm\r\nBEGIN:STANDARD\r\nDTSTART:19701025T030000\r\nTZOFFSETFROM:+0200\r\nTZOFFSETTO:+0100\r\nTZNAME:CET\r\n"
      "RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU\r\nEND:STANDARD\r\nBEGIN:DAYLIGHT\r\nDTSTART:19700329T020000\r\nTZOFFSETFROM:+0100\r\nTZOFFSETTO:+0200\r\nTZNAME:CEST\r\n"
      "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU\r\nEND:DAYLIGHT\r\nEND:VTIMEZONE\r\n")

def build(evs):
    f = lambda d: d.strftime("%Y%m%dT%H%M%S")
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//STF seniorvandring Farsta//SV", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
         "X-WR-CALNAME:STF:s seniorvandring i Farsta", "X-WR-TIMEZONE:Europe/Stockholm",
         "REFRESH-INTERVAL;VALUE=DURATION:PT6H", "X-PUBLISHED-TTL:PT6H"]
    body = "\r\n".join(fold_line(x) for x in L) + "\r\n" + TZ
    for e in evs:
        ev = ["BEGIN:VEVENT", f"UID:stf-farsta-{e['start']:%Y%m%d}@seniorvandring", "DTSTAMP:20260101T000000Z",
              f"DTSTART;TZID=Europe/Stockholm:{f(e['start'])}", f"DTEND;TZID=Europe/Stockholm:{f(e['start'] + timedelta(hours=DURATION_H))}",
              "SUMMARY:" + esc("STF:s seniorvandring i Farsta")]
        if e["place"]: ev.append("LOCATION:" + esc(e["place"]))
        if e["desc"]: ev.append("DESCRIPTION:" + esc(e["desc"]))
        ev.append("END:VEVENT")
        body += "\r\n".join(fold_line(x) for x in ev) + "\r\n"
    return body + "END:VCALENDAR\r\n"

if __name__ == "__main__":
    evs = events(get_csv())
    if not evs: sys.exit("Hittade inga träffar i bladet. Behåller den gamla kalenderfilen.")
    open(OUT, "w", encoding="utf-8", newline="").write(build(evs))
    print(f"Skrev {len(evs)} träffar till {OUT}")
