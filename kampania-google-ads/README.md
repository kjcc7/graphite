# Google Ads: instruktor narciarstwa, Karpacz (Kopa)

Projekt kampanii w wyszukiwarce. Nic nie zostało utworzone na koncie Google Ads.

| Kampania | Kto ją zobaczy | Budżet dzienny (zaakceptowany 30.12.2026) |
|---|---|---|
| Narty / Karpacz / Polska | Osoby z całej Polski, które wpisują „karpacz” lub „kopa” (planują wyjazd) | 20 zł |
| Narty / Na miejscu | Osoby przebywające w Karpaczu i Jeleniej Górze, także przy ogólnych hasłach | 10 zł |

- Strategia: maksymalizacja kliknięć, limit 3 zł za kliknięcie. Po zebraniu ok. 15–30 zapytań w miesiącu można przejść na maksymalizację konwersji.
- Sieć: tylko wyszukiwarka Google, bez sieci reklamowej i partnerów.
- Koszt maksymalny: ok. 30 zł dziennie, czyli ok. 912 zł miesięcznie.

## Dane z Planera słów kluczowych (Polska, 30.12.2026)

| Hasło | Wyszukania / mies. (średnia roczna) | Stawka za górę strony |
|---|---|---|
| szkoła narciarska karpacz | 210 | 0,48–2,66 |
| nauka jazdy na nartach karpacz | 170 | 0,20–2,70 |
| instruktor narciarstwa | 480 | 0,65–2,04 |
| nauka jazdy na nartach dla dzieci | 480 | 0,99–2,56 |
| nauka jazdy na nartach dla dorosłych | 210 | 1,01–1,72 |

Stawki są w walucie konta (założenie: zł). Zimą wyszukań jest zwykle więcej niż wynosi średnia roczna.

## Przed uruchomieniem

1. Opublikuj stronę z `instruktor-narty/` (gałąź `claude/dazzling-wright-sqcj38`): domena, imię i nazwisko, telefon, adres formularza, ceny.
2. ~~Potwierdź fakty użyte w reklamach~~ Potwierdzone 30.12.2026: SITN PZN, 25 lat stażu, były zawodnik alpejski, praca w Austrii, pomoc w doborze sprzętu i dojeździe.
3. Załóż osobne konto Google Ads dla instruktora. Obecnie podłączone należy do restauracji.
4. Dodaj numer telefonu jako komponent „Połączenie” i ustaw pomiar wysłanych formularzy oraz kliknięć w telefon.
5. Uruchom `python3 generuj.py twoja-domena.pl` i zaimportuj `import-google-ads-editor.csv` w Google Ads Editor (Konto > Importuj > Z pliku).
6. Po imporcie sprawdź w Edytorze lokalizacje, język, sieci, limit stawki i komponenty. Import nie był testowany w samym Edytorze. Obie kampanie mają status „Wstrzymana”.

Teksty reklam: [teksty-reklam.md](teksty-reklam.md)
