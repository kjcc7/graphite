# Grafik zmian — Gospoda pod Brzozami

Aplikacja webowa (jeden plik `index.html`, bez instalacji), która układa tygodniowy grafik pracy na podstawie danych o ruchu w restauracji.

## Uruchomienie

Otwórz `index.html` w przeglądarce. Dane zapisują się lokalnie w przeglądarce (localStorage).

## Jak to działa

1. **Dane o ruchu** – import CSV z POS/rezerwacji (np. `data;godzina;goscie`, znaczniki czasu paragonów lub `dzień;godzina;goście`). Aplikacja sumuje gości w każdej godzinie i liczy średnią dla każdego dnia tygodnia. Prognozę można poprawić ręcznie i skorygować procentowo.
2. **Zapotrzebowanie** – dla każdej godziny i stanowiska: `max(minimum, ⌈goście ÷ goście na osobę⌉)`. Godziny przygotowania i zamykania obsadzane są minimum.
3. **Zmiany** – algorytm układa zmiany (min./maks. długość) tak, by pokryć szczyty.
4. **Przydział** – zmiany trafiają do pracowników z uwzględnieniem stanowisk, niedostępności, limitu godzin i dni w tygodniu, preferencji pory dnia oraz 11 h odpoczynku dobowego (art. 132 KP). Nieobsadzone zmiany są oznaczane jako wakaty.
5. **Eksport** – kopiowanie do Excela/Arkuszy Google lub pobranie CSV.
