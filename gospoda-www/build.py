#!/usr/bin/env python3
"""Buduje stronę gospodapodbrzozami.net: src/ -> public/.

Ceny i dania zmieniaj tylko w src/menu.json, potem uruchom: python3 build.py
Z tego pliku powstają: menu w HTML, dane strukturalne (JSON-LD) i index.md.
"""
import json
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).parent
SRC, OUT = ROOT / "src", ROOT / "public"
URL = "https://www.gospodapodbrzozami.net/"
OPENS, CLOSES = "13:00", "20:00"
# Oficjalne profile (Facebook, Instagram, Mapy Google...). Tylko potwierdzone linki.
SAME_AS = []

menu = json.loads((SRC / "menu.json").read_text("utf-8"))
icons = json.loads((SRC / "icons.json").read_text("utf-8"))
allergens, sections = menu["allergens"], menu["sections"]
prices = [i["price"] for s in sections for i in s["items"]]
PRICE_RANGE = f"{min(prices)}–{max(prices)} zł"


def price(item):
    return f"{item['price']} zł" + (f" / {item['unit']}" if "unit" in item else "")


def fill(name, **values):
    text = (SRC / name).read_text("utf-8")
    for key, value in values.items():
        assert "{{" + key + "}}" in text, f"{name}: brak {key}"
        text = text.replace("{{" + key + "}}", value)
    assert "{{" not in text, f"{name}: niewypełniony znacznik"
    return text


def item_html(i):
    out = f'<li><div class="row"><b>{escape(i["name"])}</b><span class="p">{price(i)}</span></div>'
    if "desc" in i:
        out += f'<div class="d">{escape(i["desc"])}</div>'
    if "allergens" in i:
        out += '<div class="al">' + "".join(f"<span>{allergens[a]}</span>" for a in i["allergens"]) + "</div>"
    return out + "</li>"


def item_schema(i):
    offer = {"@type": "Offer", "price": f"{i['price']}.00", "priceCurrency": "PLN"}
    if "unit" in i:
        offer["description"] = i["unit"]
    out = {"@type": "MenuItem", "name": i["name"]}
    if "desc" in i:
        out["description"] = i["desc"]
    return {**out, "offers": offer}


DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
restaurant = {
    "@type": "Restaurant", "@id": URL + "#restaurant", "name": "Gospoda pod Brzozami", "url": URL,
    "image": URL + "img/hero-bar.jpg", "logo": URL + "img/logo-gospoda.png",
    "address": {"@type": "PostalAddress", "streetAddress": "ul. Skalna 7", "addressLocality": "Karpacz",
                "postalCode": "58-540", "addressRegion": "dolnośląskie", "addressCountry": "PL"},
    "description": "Restauracja w Karpaczu z domową kuchnią polską: zupy, pierogi, golonka, schabowy, żurek. Ogródek, ul. Skalna 7.",
    "telephone": "+48515078522", "email": "biuro@gospodapodbrzozami.net", "servesCuisine": ["Polska", "Domowa"],
    "priceRange": PRICE_RANGE, "hasMenu": {"@id": URL + "#menu"},
    "openingHoursSpecification": [{"@type": "OpeningHoursSpecification", "dayOfWeek": DAYS, "opens": OPENS, "closes": CLOSES}],
}
if SAME_AS:
    restaurant["sameAs"] = SAME_AS
graph = {"@context": "https://schema.org", "@graph": [
    restaurant,
    {"@type": "WebSite", "@id": URL + "#website", "name": "Gospoda pod Brzozami", "url": URL, "inLanguage": "pl",
     "publisher": {"@id": URL + "#restaurant"}},
    {"@type": "Menu", "@id": URL + "#menu", "name": "Menu", "url": URL + "#menu", "inLanguage": "pl",
     "hasMenuSection": [{"@type": "MenuSection", "name": s["title"],
                         "hasMenuItem": [item_schema(i) for i in s["items"]]} for s in sections]},
]}

pages = {
    "about.html": ("O nas", "Gospoda pod Brzozami w Karpaczu: drewniany dom z ogródkiem i domowa kuchnia polska przy ul. Skalnej 7."),
    "contact.html": ("Kontakt", "Kontakt do Gospody pod Brzozami: ul. Skalna 7, Karpacz, tel. 515 078 522. Codziennie 13:00–20:00."),
    "privacy.html": ("Polityka prywatności", "Polityka prywatności strony Gospody pod Brzozami w Karpaczu."),
}

md = [f"""# Gospoda pod Brzozami

> Restauracja w Karpaczu z domową kuchnią polską: zupy, pierogi, golonka, schabowy, żurek. Ogródek.

- Adres: ul. Skalna 7, 58-540 Karpacz
- Godziny otwarcia: codziennie {OPENS}–{CLOSES}
- Telefon: +48 515 078 522
- E-mail: biuro@gospodapodbrzozami.net

## Menu

Do dań głównych podajemy frytki lub ziemniaki i zestaw surówek, chyba że opis mówi inaczej. Ceny w złotych (PLN).
"""]
for s in sections:
    md.append(f"### {s['title']}\n")
    for i in s["items"]:
        line = f"- **{i['name']}** – {price(i)}"
        if "desc" in i:
            line += f". {i['desc']}"
        if "allergens" in i:
            line += " Alergeny: " + ", ".join(allergens[a] for a in i["allergens"]) + "."
        md.append(line)
    md.append("")
md.append("Przy zupach podajemy główne alergeny. O skład pozostałych dań zapytaj obsługę.\n\n## Strony\n")
md += [f"- [{t}]({URL}{f})" for f, (t, _) in pages.items()]

llms = f"""# Gospoda pod Brzozami

> Restauracja w Karpaczu (ul. Skalna 7) z domową kuchnią polską. Czynne codziennie {OPENS}–{CLOSES}, tel. +48 515 078 522. Ceny dań: {PRICE_RANGE}.

## Najważniejsze strony

- [Menu i ceny (Markdown)]({URL}index.md): pełne menu z cenami, opisami i podanymi alergenami
- [Strona główna]({URL}): menu, zdjęcia, godziny otwarcia i dojazd
- [O nas]({URL}about.html): o restauracji
- [Kontakt]({URL}contact.html): adres, telefon, e-mail i godziny otwarcia

## Optional

- [Polityka prywatności]({URL}privacy.html): przetwarzanie danych osobowych
"""

robots = f"""User-agent: *
Content-Signal: search=yes, ai-input=yes, ai-train=no
Disallow: /wp-admin/
Allow: /wp-admin/admin-ajax.php

Sitemap: {URL}sitemap.xml
"""
today = date.today().isoformat()
sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
    f"  <url>\n    <loc>{URL}{p}</loc>\n    <lastmod>{today}</lastmod>\n  </url>\n" for p in ["", *pages]) + "</urlset>\n"

files = {
    "index.html": fill(
        "index.html",
        TABS="".join(f'<a href="#{s["id"]}">{s["title"]}</a>' for s in sections),
        MENU="\n".join(f'<div class="cat" id="{s["id"]}"><h3>{s["title"]}</h3><ul>\n'
                       + "\n".join(map(item_html, s["items"])) + "</ul></div>" for s in sections),
        ALLERGENS="".join(f'<span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="{d}"/></svg>{k[0].upper() + k[1:]}</span>'
                          for k, d in icons.items()),
        JSONLD=json.dumps(graph, ensure_ascii=False).replace("</", "<\\/")),
    "index.md": "\n".join(md) + "\n",
    "llms.txt": llms,
    "robots.txt": robots,
    "sitemap.xml": sitemap,
}
for f, (title, desc) in pages.items():
    files[f] = fill("page.html", TITLE=title, DESC=desc, FILE=f, BODY=(SRC / f).read_text("utf-8").strip())

OUT.mkdir(exist_ok=True)
for name, text in files.items():
    (OUT / name).write_text(text, "utf-8")
    print(f"{name}: {len(text.encode())} B")
missing = [f for f, t in files.items() if "[PEŁNA NAZWA FIRMY" in t]
if missing:
    print("UWAGA, przed publikacją uzupełnij nazwę firmy i NIP w:", ", ".join("src/" + m for m in missing))
