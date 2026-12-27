# Strona instruktora narciarstwa (Karpacz, Kopa)

Statyczna strona: Astro, Tailwind CSS 4, TypeScript. Projekt jest niezależny od motywu Graphite w katalogu głównym repozytorium.

```bash
cd instruktor-narty
npm install
npm run dev      # http://localhost:4321
npm run build    # sprawdzenie typów i wynik w dist/
npm run preview  # podgląd wyniku
```

Wymagany Node.js 22.23.4 lub nowszy.

## Przed publikacją

1. Uzupełnij `src/config/instructor.ts`: wartości w `[NAWIASACH]`, `siteUrl`, ceny i `form.endpoint`.
2. Wrzuć zdjęcia do `src/assets/foto/` pod nazwami z konfiguracji (`portret.jpg`, `sprzet.jpg`, `dzieci.jpg`, `dorosli.jpg`, `technika.jpg`, `sport.jpg`). Wskazówki kadrowania są w tym samym pliku.
3. Potwierdź propozycje: bezpłatne odwołanie do 24 h, minimalny wiek dziecka, treść FAQ i polityki prywatności.
4. Ustaw `published: true`. Zniknie `noindex`, a build zatrzyma się z listą braków, jeśli coś zostało nieuzupełnione.

## Formularz

Wysyła `POST` (FormData) na adres z `form.endpoint` albo ze zmiennej `PUBLIC_FORM_ENDPOINT` i oczekuje odpowiedzi 2xx. Działa z Formspree bez zmian w kodzie. Bez adresu pracuje w trybie testowym i wyraźnie informuje, że nic nie wysłano.

## Struktura

- `src/config/instructor.ts`: dane, ceny, zdjęcia, przełącznik publikacji
- `src/data/`: treści sekcji i poziomów nauki
- `src/components/`: sekcje strony
- `src/pages/`: strona główna, `nauka/[level]`, polityka prywatności, 404, robots.txt
- `src/lib/`: linki kontaktowe, kontrola braków, dane schema.org

Trasy na Kopie (`runs` w `src/data/content.ts`) pochodzą z karpaczskiarena.pl, stan na 27.12.2026. Sprawdź je przed każdym sezonem.

Font Archivo: licencja OFL, `public/fonts/OFL.txt`.
