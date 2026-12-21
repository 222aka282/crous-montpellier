import json, os, re, urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

URL = os.environ["CROUS_URL"].strip()
TOPIC = os.environ["NTFY_TOPIC"].strip()
STATE = Path(__file__).with_name("vus.json")
LINK = re.compile(r"/tools/\d+/accommodations/(\d+)")


class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = {}
        self.current = None
        self.text = []

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href") or ""
        match = LINK.search(href)
        if tag == "a" and match:
            self.current = match.group(1)
            self.found[self.current] = {"url": urljoin(URL, href), "nom": ""}

    def handle_data(self, data):
        self.text.append(data)
        if self.current:
            self.found[self.current]["nom"] += data.strip()

    def handle_endtag(self, tag):
        if tag == "a":
            self.current = None


def page_url(number):
    parts = urlsplit(URL)
    query = dict(parse_qsl(parts.query))
    query["page"] = str(number)
    return urlunsplit(parts._replace(query=urlencode(query)))


def fetch_all():
    listings = {}
    for number in range(1, 21):
        request = urllib.request.Request(
            page_url(number), headers={"User-Agent": "Mozilla/5.0 (alerte perso)"})
        with urllib.request.urlopen(request, timeout=30) as response:
            html = response.read().decode("utf-8", "replace")
        parser = Parser()
        parser.feed(html)
        new = {k: v for k, v in parser.found.items() if k not in listings}
        if not new:
            if number == 1 and "aucun logement" not in " ".join(parser.text).lower():
                raise SystemExit("Page non reconnue : vérifiez CROUS_URL ou le script.")
            break
        listings.update(new)
    return listings


def notify(listing):
    body = json.dumps({
        "topic": TOPIC,
        "title": "Nouveau logement Crous",
        "message": listing["nom"] or "Voir l'annonce",
        "click": listing["url"],
        "priority": 4,
    }).encode()
    urllib.request.urlopen(
        urllib.request.Request("https://ntfy.sh", data=body), timeout=30)


def main():
    seen = set(json.loads(STATE.read_text())) if STATE.exists() else set()
    listings = fetch_all()
    for key, listing in listings.items():
        if key not in seen:
            notify(listing)
    STATE.write_text(json.dumps(sorted(listings)))
    print(f"{len(listings)} logement(s), {len(set(listings) - seen)} nouveau(x)")


if __name__ == "__main__":
    main()
