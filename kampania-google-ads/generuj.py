"""Tworzy import do Google Ads Editor i podgląd reklam. Sprawdza limity znaków Google.
Użycie: python3 generuj.py            (adres pozostaje jako [DOMENA], Editor zgłosi błąd)
        python3 generuj.py domena.pl  (gotowe adresy)"""
import csv, sys, pathlib
DOM = "https://" + (sys.argv[1] if len(sys.argv) > 1 else "[DOMENA]")
OUT = pathlib.Path(__file__).parent
UTM = "?utm_source=google&utm_medium=cpc&utm_campaign="

WSP_N = ["Instruktor SITN PZN", "Ponad 25 lat doświadczenia", "Lekcje indywidualne na Kopie",
         "Pomoc w doborze sprzętu", "Zapytaj o wolny termin", "Były zawodnik alpejski"]
GRUPY = [
 dict(k="Narty | Karpacz | Polska", g="Instruktor Karpacz", url="/", utm="karpacz-polska", p=("instruktor", "karpacz"),
  kw=["instruktor narciarski karpacz", "instruktor narciarstwa karpacz", "instruktor nart karpacz",
      "nauka jazdy na nartach karpacz", "lekcje narciarstwa karpacz", "szkoła narciarska karpacz",
      "szkółka narciarska karpacz", "instruktor narciarski kopa"],
  n=["Instruktor narciarski Karpacz", "Nauka jazdy na nartach", "Lekcje narciarstwa Karpacz",
     "Dzieci, dorośli, rodziny", "Jeden instruktor, jeden plan", "Od pierwszych skrętów"] + WSP_N,
  d=["Indywidualne lekcje narciarstwa na Kopie w Karpaczu. Instruktor SITN PZN, 25 lat stażu.",
     "Ustalimy cel, godzinę i trasę. Pomogę też dobrać sprzęt i zaplanować dojazd na stok.",
     "Uczę dzieci i dorosłych: od pierwszego zjazdu po carving. Zapytaj o wolny termin.",
     "Uczyłem w szkółkach w Austrii i w Polsce. Dziś prowadzę lekcje na Kopie w Karpaczu."]),
 dict(k="Narty | Karpacz | Polska", g="Dzieci Karpacz", url="/nauka/dzieci", utm="karpacz-polska", p=("dzieci", "karpacz"),
  kw=["nauka jazdy na nartach dla dzieci karpacz", "instruktor narciarski dla dziecka karpacz",
      "szkółka narciarska dla dzieci karpacz", "narty dla dzieci karpacz", "lekcje nart dla dzieci karpacz"],
  n=["Narty dla dzieci w Karpaczu", "Nauka nart dla dzieci", "Pierwsze skręty dziecka",
     "Bezpiecznie i przez zabawę", "Tempo dobrane do dziecka", "Rozmowa z rodzicem po lekcji"] + WSP_N,
  d=["Najpierw hamowanie i oswojenie ze sprzętem, potem skręty i wyciąg. Lekcje na Kopie.",
     "Indywidualne lekcje dla dzieci w Karpaczu. Instruktor SITN PZN z 25-letnim stażem.",
     "Krótkie zadania, przerwy i zabawa. Po lekcji powiem, co już działa i co ćwiczyć dalej.",
     "Pomogę dobrać narty, buty i kask do wzrostu i poziomu dziecka. Zapytaj o termin."]),
 dict(k="Narty | Karpacz | Polska", g="Dorośli Karpacz", url="/nauka/dorosli", utm="karpacz-polska", p=("dorosli", "karpacz"),
  kw=["nauka jazdy na nartach dla dorosłych karpacz", "nauka jazdy na nartach od podstaw karpacz",
      "instruktor narciarski dla dorosłych karpacz", "lekcje nart dla początkujących karpacz"],
  n=["Narty dla dorosłych od zera", "Nauka nart w Karpaczu", "Wracasz na narty po latach?",
     "Spokojnie, w Twoim tempie", "Kontrola prędkości i skrętu", "Zacznij na łagodnym stoku"] + WSP_N,
  d=["Zaczynamy od hamowania i kontroli prędkości. Tempo lekcji ustalasz Ty, nie plan.",
     "Lekcje dla dorosłych początkujących i wracających na narty. Kopa, Karpacz.",
     "Instruktor SITN PZN, 25 lat stażu w Polsce i Austrii. Lekcje indywidualne w Karpaczu.",
     "Łagodna trasa, jasny cel i dwa ćwiczenia do samodzielnej jazdy. Zapytaj o termin."]),
 dict(k="Narty | Na miejscu", g="Szukają na miejscu", url="/", utm="na-miejscu", p=("instruktor", "karpacz"),
  kw=["instruktor narciarski", "instruktor narciarstwa", "nauka jazdy na nartach", "lekcje narciarstwa",
      "szkoła narciarska", "szkółka narciarska", "nauka jazdy na nartach dla dzieci",
      "nauka jazdy na nartach dla dorosłych"],
  n=["Jesteś teraz w Karpaczu?", "Instruktor narciarski Karpacz", "Lekcja nart na Kopie",
     "Nauka jazdy na nartach", "Dzieci, dorośli, rodziny", "Zadzwoń i ustal godzinę"] + WSP_N,
  d=["Jesteś w Karpaczu lub okolicy? Zapytaj o wolną godzinę z instruktorem na Kopie.",
     "Indywidualne lekcje dla dzieci i dorosłych. Instruktor SITN PZN, 25 lat stażu.",
     "Ustalimy cel, godzinę i trasę. Pomogę też dobrać sprzęt i zaplanować dojazd na stok.",
     "Gdy na górze wieje, uczymy się na niższych trasach albo przekładamy lekcję."]),
]
KAMP = {"Narty | Karpacz | Polska": ("20.00", [("Poland", 2616)]),
        "Narty | Na miejscu": ("10.00", [("Karpacz,Lower Silesian Voivodeship,Poland", 1011210),
                                         ("Jelenia Gora,Lower Silesian Voivodeship,Poland", 9196288)])}
WYKL = ["praca", "zarobki", "kurs instruktora", "kurs instruktorski", "kurs na instruktora", "jak zostać",
        "uprawnienia", "legitymacja", "egzamin", "snowboard", "snowboardu", "snowboardzie", "biegowe", "biegówki",
        "skitour", "skitury", "używane", "olx", "allegro", "youtube", "film", "pdf", "za darmo", "kamera", "kamery",
        "karnet", "karnety", "skipass", "pogoda", "wypożyczalnia", "serwis nart", "padaśnieg"]
LINKI = [("Nauka dla dzieci", "/nauka/dzieci", "Bezpieczeństwo i pierwsze skręty", "Tempo dobrane do dziecka"),
         ("Dorośli od zera", "/nauka/dorosli", "Kontrola prędkości i równowaga", "Spokojnie, w Twoim tempie"),
         ("Technika i carving", "/nauka/technika", "Analiza wideo przejazdu", "Dla osób, które już jeżdżą"),
         ("Trening sportowy", "/nauka/sport", "Sylwetka, rytm i tyczki", "Prowadzi były zawodnik")]
OBJ = ["Instruktor SITN PZN", "25 lat doświadczenia", "Lekcje indywidualne", "Dzieci i dorośli",
       "Pomoc w doborze sprzętu", "Pomoc w dojeździe"]

bledy = []
def lim(t, n):
    if len(t) > n: bledy.append(f"{len(t)}/{n}: {t}")
for g in GRUPY:
    assert len(g["n"]) <= 15 and len(set(g["n"])) == len(g["n"]) and len(g["d"]) == 4, g["g"]
    [lim(t, 30) for t in g["n"]]; [lim(t, 90) for t in g["d"]]; [lim(t, 15) for t in g["p"]]
    for t in g["kw"]:
        for w in WYKL:
            if f" {w} " in f" {t} ": bledy.append(f"wykluczenie '{w}' blokuje '{t}'")
for t, _, a, b in LINKI: lim(t, 25); lim(a, 35); lim(b, 35)
[lim(t, 25) for t in OBJ]
if bledy: sys.exit("\n".join(bledy))

R = []
for k, (b, loc) in KAMP.items():
    utm = next(g["utm"] for g in GRUPY if g["k"] == k)
    R.append({"Campaign": k, "Campaign Type": "Search", "Networks": "Google search", "Budget": b, "Budget type": "Daily",
              "Bid Strategy Type": "Maximize clicks", "Maximum CPC bid limit": "3.00", "Languages": "pl",
              "Targeting method": "Location of presence" if "miejscu" in k else "Location of presence or Area of interest",
              "Campaign Status": "Paused"})
    R += [{"Campaign": k, "Location": n, "ID": i} for n, i in loc]
    R += [{"Campaign": k, "Keyword": w, "Criterion Type": "Campaign Negative Phrase"} for w in WYKL]
    R += [{"Campaign": k, "Link Text": t, "Final URL": DOM + u + UTM + utm, "Description Line 1": a, "Description Line 2": c} for t, u, a, c in LINKI]
    R += [{"Campaign": k, "Callout text": t} for t in OBJ]
for g in GRUPY:
    b = {"Campaign": g["k"], "Ad Group": g["g"]}
    R.append({**b, "Ad Group Type": "Standard", "Ad Group Status": "Enabled"})
    R += [{**b, "Keyword": w, "Criterion Type": m, "Status": "Enabled"} for w in g["kw"] for m in ("Exact", "Phrase")]
    R.append({**b, "Ad type": "Responsive search ad", "Final URL": DOM + g["url"] + UTM + g["utm"], "Path 1": g["p"][0], "Path 2": g["p"][1],
              **{f"Headline {i}": t for i, t in enumerate(g["n"], 1)}, **{f"Description {i}": t for i, t in enumerate(g["d"], 1)}, "Status": "Enabled"})
kol = list(dict.fromkeys(c for r in R for c in r))
with open(OUT / "import-google-ads-editor.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, kol); w.writeheader(); w.writerows(R)

m = ["# Teksty reklam\n", "Plik tworzy `generuj.py`. Google sam układa nagłówki i teksty w różne zestawy.\n"]
for g in GRUPY:
    m += [f"## {g['g']}\n", f"Kampania: {g['k'].replace('|', '/')}. Strona docelowa: `{g['url']}`\n", "**Nagłówki**\n"]
    m += [f"- {t} ({len(t)})" for t in g["n"]] + ["\n**Teksty**\n"] + [f"- {t} ({len(t)})" for t in g["d"]]
    m += ["\n**Słowa kluczowe** (dopasowanie ścisłe i do wyrażenia)\n"] + [f"- {t}" for t in g["kw"]] + [""]
m += ["## Linki do podstron\n"] + [f"- **{t}**: {a}. {b}." for t, _, a, b in LINKI] + ["\n## Objaśnienia\n"] + [f"- {t}" for t in OBJ]
m += ["\n## Wykluczające słowa kluczowe\n", ", ".join(WYKL)]
(OUT / "teksty-reklam.md").write_text("\n".join(m) + "\n", encoding="utf-8")
print(len(R), "wierszy, limity znaków OK")
