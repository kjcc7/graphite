# gospodapodbrzozami.net

Źródła strony restauracji.

- `src/menu.json` – dania i ceny (jedyne miejsce do zmian w menu)
- `src/*.html` – treść stron, `build.py` – generator (profile społecznościowe: `SAME_AS`)
- `public/` – gotowe pliki do wgrania do `public_html` (zdjęcia z `img/` są tylko na serwerze)
- `htaccess-agent-ready.conf` – blok do wstawienia w `.htaccess` przed `# BEGIN Nowa strona`

Budowanie: `python3 build.py`. Podpisy cen pod zdjęciami w `src/index.html` (`data-cap`) zmienia się ręcznie.

Przed publikacją uzupełnij nazwę firmy i NIP w `src/privacy.html`.
