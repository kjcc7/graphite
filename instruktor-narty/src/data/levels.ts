import type { PhotoKey } from '@/config/instructor';

export interface Level {
  slug: PhotoKey & ('dzieci' | 'dorosli' | 'technika' | 'sport');
  name: string;
  short: string;
  metaTitle: string;
  metaDescription: string;
  lead: string;
  goals: { title: string; text: string }[];
  lesson: string[];
  runs: string;
  gear: string;
  ready: string;
}

export const levels: Level[] = [
  {
    slug: 'dzieci',
    name: 'Dzieci i pierwsze kroki',
    short: 'Bezpieczeństwo, zabawa, pierwsze skręty',
    metaTitle: 'Nauka jazdy na nartach dla dzieci w Karpaczu, Kopa',
    metaDescription:
      'Pierwsze lekcje narciarstwa dla dzieci na Kopie w Karpaczu: bezpieczeństwo, zabawa i pierwsze skręty z instruktorem SITN PZN z 25-letnim stażem.',
    lead: 'Dziecko uczy się przez zabawę, ale kolejność jest stała: najpierw oswojenie ze sprzętem i zatrzymanie, dopiero potem skręty i wyciąg.',
    goals: [
      { title: 'Zatrzymanie na zawołanie', text: 'Pług, który naprawdę hamuje. Bez tego nie wjeżdżamy wyżej.' },
      { title: 'Pierwsze skręty', text: 'Zmiana kierunku w zabawie: slalom między pachołkami, gonienie instruktora.' },
      { title: 'Samodzielność na wyciągu', text: 'Wsiadanie, jazda i wysiadanie bez paniki, a do tego proste zasady na stoku.' },
    ],
    lesson: [
      'Sprawdzam buty, kask i ubranie. Zimne stopy kończą lekcję szybciej niż zmęczenie.',
      'Kilka minut bez nart lub na jednej narcie: równowaga, przesuwanie, wstawanie.',
      'Krótkie zjazdy z jednym zadaniem naraz i przerwą, zanim dziecko o nią poprosi.',
      'Na koniec rozmowa z rodzicem: co już działa i co ćwiczyć na następnej lekcji.',
    ],
    runs: 'Zaczynamy na płaskim i przy taśmie Kubuś, a gdy dziecko pewnie hamuje, przechodzimy na trasę Liczykrupa.',
    gear: 'Narty sięgające mniej więcej do brody, miękkie buty bez zapasu „na wyrost”, kask i gogle. Kijki na początku nie są potrzebne.',
    ready: 'Dziecko zatrzymuje się w wybranym miejscu, skręca w obie strony i spokojnie korzysta z wyciągu.',
  },
  {
    slug: 'dorosli',
    name: 'Dorośli od zera do pewności',
    short: 'Kontrola prędkości, równowaga, płynność',
    metaTitle: 'Nauka jazdy na nartach dla dorosłych od zera, Karpacz Kopa',
    metaDescription:
      'Lekcje narciarstwa dla dorosłych początkujących i wracających na narty. Kopa w Karpaczu, instruktor SITN PZN, 25 lat stażu w Polsce i Austrii.',
    lead: 'Dorośli najczęściej boją się prędkości, nie nart. Dlatego zaczynamy od tego, jak ją w każdej chwili zmniejszyć.',
    goals: [
      { title: 'Kontrola prędkości', text: 'Hamowanie pługiem i dobór toru jazdy, dzięki którym to Ty decydujesz, jak szybko jedziesz.' },
      { title: 'Równowaga', text: 'Ciężar ciała nad stopami, bez odchylania się do tyłu, które męczy uda i odbiera sterowność.' },
      { title: 'Płynność', text: 'Łączenie skrętów w jeden rytm i stopniowe przejście od pługu do nart prowadzonych równolegle.' },
    ],
    lesson: [
      'Krótka rozmowa: kondycja, wcześniejsze próby, urazy, obawy.',
      'Podstawy na łagodnym stoku: postawa, ześlizg, pług, zatrzymanie.',
      'Pierwsze skręty i wyciąg. Tempo ustala uczeń, nie plan.',
      'Podsumowanie z dwoma ćwiczeniami do samodzielnej jazdy.',
    ],
    runs: 'Łagodne i szerokie trasy: Liczykrupa, Jan i Złotówka. Daje to dużo miejsca na spokojny, szeroki skręt.',
    gear: 'Krótsze, wybaczające błędy narty i wygodny, ale trzymający piętę but. Kask zalecam każdemu dorosłemu.',
    ready: 'Zjeżdżasz łatwą trasą bez zatrzymywania się ze strachu i wiesz, jak zwolnić, gdy robi się tłoczno.',
  },
  {
    slug: 'technika',
    name: 'Doskonalenie techniki',
    short: 'Carving, zmienne warunki, analiza wideo',
    metaTitle: 'Doskonalenie techniki i carving w Karpaczu, Kopa',
    metaDescription:
      'Szkolenie dla jeżdżących: carving, jazda w zmiennych warunkach i analiza wideo na Kopie w Karpaczu. Prowadzi były zawodnik i instruktor SITN PZN.',
    lead: 'Jeździsz, ale od kilku sezonów tak samo. Nagranie zwykle pokazuje jeden błąd, który ciągnie za sobą pozostałe, i od niego zaczynamy.',
    goals: [
      { title: 'Skręt na krawędzi', text: 'Wczesne zakrawędziowanie i prowadzenie narty po łuku zamiast ześlizgu.' },
      { title: 'Zmienne warunki', text: 'Twardy poranny sztruks, popołudniowe odsypy, lód i świeży śnieg: na Kopie potrafią trafić się w jednym dniu.' },
      { title: 'Analiza wideo', text: 'Nagranie przejazdu, jedna konkretna poprawka i nagranie po niej, żeby różnicę było widać.' },
    ],
    lesson: [
      'Przejazd diagnostyczny i nagranie z dwóch stron.',
      'Wybór jednego elementu, który da największą zmianę.',
      'Ćwiczenia na łatwiejszej trasie, bez walki o przetrwanie.',
      'Przeniesienie poprawki na stromszy stok i ponowne nagranie.',
    ],
    runs: 'Złotówka i Euro do ćwiczeń, a przy dobrych warunkach Grosik i zjazd „Z Kopy”.',
    gear: 'Naostrzone krawędzie robią większą różnicę niż nowy model nart. Długość i promień skrętu dobieramy do stylu jazdy.',
    ready: 'Jedziesz skrętem ciętym na trasie o średniej trudności i umiesz zmienić technikę, gdy zmienia się śnieg.',
  },
  {
    slug: 'sport',
    name: 'Jazda sportowa',
    short: 'Sylwetka, rytm, tyczki i starty',
    metaTitle: 'Trening sportowy narciarstwa alpejskiego, Karpacz',
    metaDescription:
      'Trening narciarski pod tyczki i starty amatorskie: sylwetka, rytm, linia przejazdu. Prowadzi były zawodnik narciarstwa alpejskiego, instruktor SITN PZN.',
    lead: 'Trening dla osób, które chcą mierzyć czas: startujących w amatorskich zawodach, młodzieży z klubów i dorosłych wracających do ścigania.',
    goals: [
      { title: 'Ustawienie sylwetki', text: 'Stabilny tułów, praca nóg pod spodem i nacisk na nartę zewnętrzną przez cały łuk.' },
      { title: 'Rytm i linia', text: 'Wczesne wejście w skręt i patrzenie dwie bramki do przodu, a nie na najbliższą tyczkę.' },
      { title: 'Przygotowanie do startu', text: 'Rozgrzewka, oglądanie trasy, pierwsze bramki i plan na dzień zawodów.' },
    ],
    lesson: [
      'Rozgrzewka i przejazdy wolne z zadaniem technicznym.',
      'Krótkie odcinki rytmowe na niskich tyczkach lub szczotkach.',
      'Przejazdy z nagraniem i pomiarem, omówienie między przejazdami.',
      'Rozjazd i notatka: co poprawić przed kolejnym treningiem.',
    ],
    runs: 'Technika wolna na Grosiku i trasie „Z Kopy”. Tyczki tylko na odcinku uzgodnionym wcześniej z ośrodkiem, dlatego termin ustalamy z wyprzedzeniem.',
    gear: 'Narty dobrane do dyscypliny, serwis krawędzi przed każdym treningiem, ochraniacze i kask z osłoną szczęki do slalomu.',
    ready: 'Powtarzasz ten sam przejazd równo, a nie raz szybko i raz przypadkiem.',
  },
];
