import { instructor as i, type PriceKey } from '@/config/instructor';

export const nav = [
  { href: '/#od-pomyslu-do-stoku', label: 'Jak to działa' },
  { href: '/#o-mnie', label: 'O mnie' },
  { href: '/#nauka', label: 'Nauka' },
  { href: '/#kopa', label: 'Kopa' },
  { href: '/#cennik', label: 'Cennik' },
  { href: '/#faq', label: 'Pytania' },
];

export const trust = [
  { value: `${i.yearsOfExperience}+ lat`, label: 'nauczania dzieci i dorosłych' },
  { value: 'SITN PZN', label: 'ważne uprawnienia instruktora' },
  { value: 'Austria i Polska', label: 'praca w szkółkach narciarskich' },
  { value: 'Były zawodnik', label: 'narciarstwa alpejskiego' },
  { value: 'Karpacz, Kopa', label: 'główna baza zimą' },
];

export const steps = [
  {
    title: 'Pomysł i plan',
    text: 'Rozmawiamy o tym, kto jedzie, w jakim jest wieku, co już umie i czego się obawia. Na tej podstawie proponuję liczbę lekcji, porę dnia i trasę na start.',
    you: 'Ty: jeden telefon lub formularz',
  },
  {
    title: 'Sprzęt najwyższej klasy',
    text: 'Podajesz wzrost, wagę, rozmiar buta i poziom. Koordynuję dobór i wypożyczenie nart, butów, kasku i ochraniaczy, żeby na miejscu została tylko przymiarka.',
    you: 'Ty: cztery wymiary i przymiarka',
  },
  {
    title: 'Dojazd na stok',
    text: 'Ustalam transfer z miejsca noclegu albo podpowiadam, gdzie zaparkować i o której wyjechać, żeby zdążyć przed kolejką do wyciągu na Kopę.',
    you: 'Ty: adres i godzina odbioru',
  },
  {
    title: 'Jazda na nartach',
    text: 'Lekcja z jednym jasnym celem, nagranie przejazdu tam, gdzie pomaga, i krótkie podsumowanie: co już działa i co ćwiczymy następnym razem.',
    you: 'Ty: jedziesz',
  },
];

export const timeline = [
  {
    title: 'Zawodnik',
    text: 'Starty w narciarstwie alpejskim nauczyły mnie pracy nad detalem: linii przejazdu, krawędzi i powtarzalności.',
    detail: i.career.racing,
  },
  {
    title: 'Szkółki w Austrii',
    text: 'Praca w systemie, w którym liczy się metodyka, punktualność i bezpieczeństwo grupy, z gośćmi w każdym wieku.',
    detail: i.career.austria,
  },
  {
    title: 'Szkółki w Polsce',
    text: 'Krótszy sezon, tłok i zmienny śnieg. Tu nauczyłem się dobierać trasę i godzinę do ucznia, a nie odwrotnie.',
    detail: i.career.poland,
  },
  {
    title: 'Dziś: Kopa w Karpaczu',
    text: 'Uczę indywidualnie i rodzinnie na Kopie, a na życzenie prowadzę szkolenia w innych ośrodkach i w Austrii.',
    detail: '',
  },
];

/** Długości i różnice wzniesień: oficjalna strona ośrodka, stan na 27.12.2026. */
export const runs = [
  { name: 'Kubuś', length: 50, drop: 5, who: 'Dzieci, pierwszy kontakt z nartami' },
  { name: 'Liczykrupa', length: 900, drop: 124, who: 'Początkujący, pierwsze pełne zjazdy' },
  { name: 'Jan', length: 750, drop: 102, who: 'Początkujący, szeroki i spokojny skręt' },
  { name: 'Złotówka', length: 850, drop: 142, who: 'Pewniejsi początkujący, ćwiczenia techniki' },
  { name: 'Euro', length: 700, drop: 127, who: 'Średnio zaawansowani' },
  { name: 'Grosik', length: 1000, drop: 243, who: 'Dobrze jeżdżący, trening' },
  { name: 'Z Kopy', length: 1500, drop: 400, who: 'Dobrze jeżdżący, najdłuższy zjazd' },
];

export const conditions = [
  {
    title: 'Rano',
    text: 'Najrówniejszy śnieg i najmniej ludzi są zwykle tuż po otwarciu, dlatego na tę porę planuję technikę i pierwsze lekcje. Po mroźnej nocy bywa twardo, więc początkującym proponuję start nieco później.',
  },
  {
    title: 'W ciągu dnia',
    text: 'Około południa robi się tłoczniej, a na stoku tworzą się odsypy. To dobra pora na przerwę dla dzieci albo na naukę jazdy w zmiennych warunkach.',
  },
  {
    title: 'Gdy na górze wieje lub jest mgła',
    text: 'Górna stacja leży na wysokości 1377 m n.p.m. i pogoda jest tam ostrzejsza niż na dole. Jeśli kolej stanie albo nic nie widać, zostajemy na niższych trasach, zmieniamy godzinę lub przekładamy lekcję.',
  },
];

export const logistics = {
  arranged: [
    'Rezerwacja nart, butów, kasku i ochraniaczy pod wzrost, wagę i poziom',
    'Termin przymiarki, żeby nie tracić na nią czasu lekcji',
    'Wymiana sprzętu, jeśli but uciska albo narta okazuje się za trudna',
    'Transfer z noclegu pod wyciąg lub plan dojazdu i parkowania',
    'Godzina i punkt spotkania oraz informacja o warunkach przed wyjazdem',
  ],
  check: [
    'Jedna para cienkich, wysokich skarpet narciarskich zamiast dwóch grubych',
    'Kask: do 16. roku życia obowiązkowy na stoku, dorosłym go zalecam',
    'Rękawice, gogle i krem z filtrem, także przy zachmurzeniu',
    'Polisa NNW i OC obejmująca narciarstwo',
    'Zapas czasu na dojazd: parking przy ulicy Olimpijskiej mieści tylko około 100 aut',
  ],
};

interface Offer { key: PriceKey; name: string; text: string; featured?: boolean }

export const individual: Offer[] = [
  { key: 'hour1', name: '1 godzina', text: 'Pierwsza lekcja dziecka albo szybka korekta jednego błędu.' },
  { key: 'hour2', name: '2 godziny', text: 'Najczęściej wystarczą, by od rozgrzewki dojść do wyraźnej zmiany.' },
  { key: 'halfDay', name: 'Pół dnia', text: 'Nauka, przerwa i utrwalenie na drugiej trasie.' },
  { key: 'fullDay', name: 'Cały dzień', text: 'Pełny program z analizą wideo, także na wyjazdach.' },
];

export const packages: (Offer & { includes: string[] })[] = [
  {
    key: 'kids',
    name: 'Pakiet dziecięcy',
    text: 'Kilka krótszych lekcji dzień po dniu.',
    includes: ['Stały instruktor przez cały pobyt', 'Tempo i przerwy dobrane do wieku', 'Informacja dla rodzica po każdej lekcji'],
  },
  {
    key: 'family',
    name: 'Pakiet rodzinny',
    text: 'Wspólny wyjazd przy różnych poziomach.',
    includes: ['Podział czasu między dzieci i dorosłych', 'Trasy, na których rodzina spotyka się przy jednym wyciągu', 'Jeden plan sprzętu i dojazdu dla wszystkich'],
  },
  {
    key: 'sport',
    name: 'Trening sportowy',
    text: 'Przygotowanie pod tyczki i starty.',
    includes: ['Plan treningu pod konkretny cel', 'Nagrania i omówienie przejazdów', 'Uzgodnienie odcinka treningowego z ośrodkiem'],
  },
];

export const faq = [
  {
    q: 'Co się dzieje, gdy na Kopie jest zła pogoda?',
    a: 'Rano sprawdzam warunki i komunikat ośrodka. Jeśli górna kolej stoi z powodu wiatru albo jest mgła, uczymy się na niższych trasach. Gdy bezpieczna lekcja nie jest możliwa, przekładamy ją na inny termin.',
  },
  {
    q: 'Od jakiego wieku dziecko może zacząć?',
    a: `Zwykle od około ${i.minChildAge} lat, ale ważniejsza od metryki jest gotowość: czy dziecko chce spróbować, wytrzyma w butach narciarskich i słucha prostych poleceń. Przy najmłodszych zaczynamy od krótkiej lekcji i decydujemy, co dalej.`,
  },
  {
    q: 'Co to znaczy „sprzęt najwyższej klasy” i ile kosztuje?',
    a: 'Chodzi o zadbane narty z naostrzonymi krawędziami i prawidłowo ustawionymi wiązaniami, buty dopasowane do stopy oraz kask i ochraniacze we właściwym rozmiarze. Koszt wypożyczenia zależy od zestawu i liczby dni. Podaję go przed rezerwacją, osobno od ceny lekcji.',
  },
  {
    q: 'Jak działa organizacja dojazdu?',
    a: 'W formularzu zaznacz potrzebę dojazdu i podaj w notatce miejsce noclegu oraz liczbę osób. Odpowiem z propozycją godziny, sposobu transferu i kosztem. Jeśli jedziesz własnym autem, dostaniesz wskazówki, gdzie zaparkować i o której wyjechać.',
  },
  {
    q: 'Czy potrzebuję ubezpieczenia NNW i OC?',
    a: 'Na stoku w Polsce polisa nie jest warunkiem lekcji, ale zdecydowanie ją zalecam. NNW obejmuje skutki własnego wypadku, a OC szkody wyrządzone innym. Sprawdź, czy polisa obejmuje narciarstwo. Przy wyjeździe do Austrii potrzebne są też karta EKUZ i ubezpieczenie kosztów leczenia oraz ratownictwa.',
  },
  {
    q: 'Jak odwołać lub przełożyć lekcję?',
    a: `Do ${i.cancellation.freeHoursBefore} godzin przed lekcją zmienisz termin lub odwołasz ją bez kosztów: wystarczy telefon albo wiadomość. Przy późniejszym odwołaniu ustalamy rozwiązanie indywidualnie, a gdy powodem jest pogoda lub zatrzymane wyciągi, szukamy nowego terminu.`,
  },
  {
    q: 'Czy karnet jest wliczony w cenę lekcji?',
    a: 'Nie, karnet kupuje się osobno w ośrodku. Przed lekcją podpowiem, jaki wystarczy. Na pierwszą godzinę nauki całodniowy zwykle nie jest potrzebny.',
  },
  {
    q: 'Czy można umówić się poza Karpaczem?',
    a: 'Tak. Prowadzę szkolenia w innych polskich ośrodkach i wyjazdy do Austrii. Wymagają wcześniejszego ustalenia terminu, noclegu i dojazdu, dlatego warto pisać z kilkutygodniowym wyprzedzeniem.',
  },
];
