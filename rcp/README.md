# RCP – rejestracja czasu pracy z terminala ZKTeco (ZMM220_TFT)

Aplikacja do sieci lokalnej: pobiera odbicia z terminala, łączy je w pary wejście–wyjście,
liczy godziny, pozwala poprawiać braki i eksportuje zestawienia
do Excela i CSV.
Po instalacji nie potrzebuje internetu.

## Struktura

```
rcp/
├── app/
│   ├── __main__.py       start serwera (python -m app)
│   ├── main.py           API, logowanie, serwowanie panelu
│   ├── config.py         ustawienia: .env + data/config.json
│   ├── database.py       SQLite (osobny plik dla symulatora)
│   ├── models.py         tabele: pracownicy, odbicia, historia zmian, synchronizacje
│   ├── device.py         komunikacja z terminalem (pyzk), ponawianie prób
│   ├── mock_device.py    symulator terminala
│   ├── sync.py           synchronizacja, deduplikacja, harmonogram w tle
│   ├── worktime.py       parowanie odbić i liczenie czasu
│   ├── reports.py        zestawienia i CSV
│   ├── public.py         osobny port tylko ze stroną /moje
│   ├── portal.py         strona pracownika /moje
│   ├── schedule.py       grafik pracy
│   ├── excel.py          zestawienia XLSX z logo
│   └── static/           panel: index.html, app.js, moje.html, moje.js, tailwind.css, logo.png, icon.png
├── frontend/             źródło stylów (potrzebne tylko przy zmianie wyglądu)
├── tests/                testy, w tym udawany terminal mówiący protokołem ZKTeco
├── data/                 powstaje przy starcie: bazy, config.json, hasło
├── .env.example  requirements.txt  requirements-dev.txt
├── start.bat  start.sh  install-debian.sh
└── Dockerfile  docker-compose.yml
```

## Uruchomienie

Wymagany Python 3.11 lub nowszy. Przy pierwszym starcie potrzebny jest internet (biblioteki).

### Windows

1. Zainstaluj Pythona z <https://www.python.org/downloads/>.
2. Skopiuj `.env.example` jako `.env`. Wpisz w nim `RCP_ADMIN_PASSWORD` i `RCP_DEVICE_IP`.
3. Uruchom dwuklikiem `start.bat`. Gdy zapora zapyta o dostęp, zezwól dla **sieci prywatnych**.
4. Otwórz <http://localhost:8000>, a z innego komputera `http://ADRES-IP-KOMPUTERA:8000`
   (adres pokaże polecenie `ipconfig`).

Start razem z systemem: Harmonogram zadań → Utwórz zadanie → wyzwalacz „Przy uruchamianiu”,
akcja: `start.bat`, opcja „Uruchom niezależnie od tego, czy użytkownik jest zalogowany”.

### Linux / Raspberry Pi

```sh
sudo apt install python3-venv
cp .env.example .env    # wpisz hasło i adres terminala
./start.sh
```

Start razem z systemem – plik `/etc/systemd/system/rcp.service` (popraw ścieżkę i użytkownika):

```ini
[Unit]
Description=RCP
After=network-online.target
Wants=network-online.target

[Service]
User=pi
WorkingDirectory=/home/pi/rcp
ExecStart=/home/pi/rcp/start.sh
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Następnie: `sudo systemctl enable --now rcp`.

### Proxmox (kontener LXC)

Utwórz kontener z szablonu Debian 12 lub 13 (512 MB RAM, 4 GB dysku, sieć DHCP przez `vmbr0`),
zaloguj się w jego konsoli jako root i uruchom:

```sh
apt update && apt install -y curl
curl -fsSL https://raw.githubusercontent.com/kjcc7/graphite/claude/vibrant-brahmagupta-gyoys1/rcp/install-debian.sh | bash
```

Skrypt instaluje usługę `rcp` i wypisuje adres oraz hasło. Uruchomiony ponownie aktualizuje
program; dane w `/var/lib/rcp` zostają.

### Docker (opcjonalnie)

```sh
cp .env.example .env
docker compose up -d --build
```

### Logowanie

Użytkownik `admin`, hasło z `RCP_ADMIN_PASSWORD`. Jeśli go nie ustawisz, zostanie wylosowane
i zapisane w `data/admin_password.txt` (w Dockerze: `docker compose exec rcp cat /data/admin_password.txt`).

**Pracownicy** mają osobną stronę `http://ADRES:8000/moje`: logują się numerem z zegara i PIN-em
(Pracownicy → Edytuj → Nadaj PIN). Widzą tylko własne godziny i grafik, bez stawek i bez możliwości
zmian. Po 5 błędnych próbach logowanie tej osoby jest wstrzymane na 15 minut.

**Strona pracownika z internetu:** `tailscale funnel --bg 8001` daje publiczny adres HTTPS. Port 8001
zawiera wyłącznie `/moje`; panelu administratora tam nie ma. Nigdy nie wystawiaj tak portu 8000.
Wyłączenie: `tailscale funnel reset`.

Panel działa po zwykłym HTTP. Nie przekierowuj jego portu do internetu; dostęp zdalny zrób przez VPN.

## Pierwsze kroki

1. **Bez zegara:** w Ustawieniach włącz „Tryb symulatora” i zapisz.
   Dane testowe trafiają do osobnej bazy `rcp_mock.db`.
2. **Z zegarem:** adres IP znajdziesz w terminalu w Menu → Comm. → Ethernet. Nadaj stały adres
   (albo rezerwację DHCP w routerze). W tym samym menu sprawdź *Comm Key* i port 4370.
3. W Ustawieniach wpisz te dane, kliknij „Testuj połączenie”, wyłącz symulator i zapisz.

Ustawienia zapisane w panelu mają pierwszeństwo przed `.env`.

## Jak liczony jest czas

- **Według kolejności** (domyślnie): 1. odbicie = wejście, 2. = wyjście, 3. = wejście itd.
- **Według klawisza**: decyduje kierunek zapisany przez terminal; wyjście na przerwę kończy
  odcinek, a powrót zaczyna nowy.
- Odcinki między parami (odbite przerwy) nie wliczają się do czasu pracy.
- Dzień z brakującym odbiciem ma status „Do weryfikacji”, a do sumy wchodzą tylko pełne pary.
- Drugie odbicie w ciągu 60 s jest pomijane (do zmiany w Ustawieniach).
- Czas pracy jest nienormowany: liczone są same godziny, bez normy i nadgodzin.
- **Stawki i kwoty** są domyślnie ukryte w raporcie, na wydruku, w Excelu i CSV. Włącza je opcja
  „Pokazuj stawki i kwoty w raportach” w Ustawieniach.
- **Stawka godzinowa** (Pracownicy → Edytuj): kwota = czas pracy × stawka z danego dnia. Podwyżkę
  wpisuje się z datą, więc wcześniejsze dni zostają ze starą stawką. Suma miesiąca jest zaokrąglana
  raz, na końcu, i może się różnić o grosze od sumy dni. Aplikacja nie liczy podatków ani składek.
- **Grafik** jest elastyczny: wystarczy zaznaczyć dzień, a godziny są opcjonalne. Dzień z grafiku bez żadnego odbicia trafia do weryfikacji, ale dopiero gdy po końcu
  zmiany (bez godzin: po końcu doby) udała się synchronizacja. Grafik nie wpływa na godziny ani kwoty; liczą się tylko odbicia.
- Czas jest liczony z sekundami i zaokrąglany w dół do minuty na dzień, więc może się różnić
  o minutę od różnicy godzin widocznych w tabeli.
- **Zmiany po północy:** ustaw „Doba zaczyna się o godzinie”, np. 4. Jedna granica obowiązuje
  wszystkich, więc musi wypadać o porze, gdy nikt nie zaczyna ani nie kończy pracy.
- Korekta nie niszczy oryginału z terminala. Każda zmiana ma autora, czas i powód w historii dnia.
  Kolejna synchronizacja nie przywraca usuniętych ani poprawionych odbić.

## Ograniczenia terminala ZMM220_TFT

| Temat | Zachowanie aplikacji |
|---|---|
| **TCP i UDP** | Tryb automatyczny próbuje TCP, potem UDP. Jeśli na pewno działa TCP, wybierz „Tylko TCP” – brak terminala wykryje się szybciej. |
| **Tylko cały odczyt** | Protokół nie umie podać samych nowych logów. Pobierana jest cała pamięć, a powtórki odrzuca baza. |
| **Blokada podczas odczytu** | Przez kilka sekund nie da się odbić; terminal jest odblokowywany także po błędzie. Blokadę można wyłączyć. |
| **Pamięć logów** | Po zapełnieniu terminal może nadpisywać stare albo odrzucać nowe odbicia. Od 90% widać ostrzeżenie. Aplikacja **nigdy nie kasuje** logów – zrób to w menu terminala po udanej synchronizacji i kopii bazy. |
| **Strefa czasowa** | Terminal zapisuje czas lokalny bez strefy. Panel pokazuje odchyłkę, a zegar można ustawić ręcznie lub automatycznie. Jeśli włączysz korektę automatyczną, wyłącz zmianę czasu (DST) w terminalu. |
| **Cofnięcie zegara** | Podczas powtórzonej godziny jesienią (2:00–3:00) kolejność odbić jest niejednoznaczna – sprawdź ten dzień ręcznie. |
| **Uszkodzone daty** | Rekord z niemożliwą datą (np. po awarii baterii) jest pomijany i zgłaszany, a reszta się pobiera. |
| **Jedno połączenie** | Podczas synchronizacji zamknij ZKTime / ZKBioTime; terminal źle znosi równoległe sesje. |
| **Pusta nazwa urządzenia** | Zamiast niej panel pokazuje platformę. |

## Kopia zapasowa

Zatrzymaj aplikację i skopiuj cały katalog `data/`. To dane osobowe – chroń kopię.

## Testy i zmiana wyglądu

```sh
pip install -r requirements-dev.txt
python -m pytest

cd frontend
npx tailwindcss@3 -c tailwind.config.js -i input.css -o ../app/static/tailwind.css --minify
```
