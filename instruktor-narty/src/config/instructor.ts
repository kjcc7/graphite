/**
 * JEDYNE MIEJSCE Z DANYMI DO UZUPEŁNIENIA.
 *
 * Wartości w [NAWIASACH] to znaczniki: na stronie są podświetlone, a dopóki
 * `published` ma wartość false, strona jest ukryta przed wyszukiwarkami (noindex).
 * Po ustawieniu `published: true` build zatrzyma się, jeśli brakuje wymaganych danych,
 * i wypisze ich listę.
 */
export const instructor = {
  published: false,

  /** Docelowy adres strony, bez ukośnika na końcu. */
  siteUrl: 'https://example.com',

  name: '[IMIĘ I NAZWISKO]',
  yearsOfExperience: 25,

  pzn: {
    title: 'Instruktor SITN PZN',
    /** Kto wydał legitymację. */
    issuer: 'Stowarzyszenie Instruktorów i Trenerów Narciarstwa PZN (SITN PZN)',
    /** Numer dokładnie tak, jak na ważnej legitymacji. */
    licenceNumber: '[NR LEGITYMACJI SITN PZN]',
    /** Np. „sezon 2026/2027”. */
    validUntil: '[WAŻNA DO]',
  },

  contact: {
    /** Numer do wyświetlenia, np. „600 000 000”. */
    phoneDisplay: '[NUMER TELEFONU]',
    /** Ten sam numer w formacie międzynarodowym, np. „+48600000000”. */
    phoneE164: '[+48…]',
    /** Numer WhatsApp: same cyfry z kierunkowym, np. „48600000000”. */
    whatsapp: '[48…]',
    whatsappMessage: 'Dzień dobry, chcę zapytać o lekcję narciarstwa na Kopie.',
    email: '[ADRES E-MAIL]',
    /** W jakich godzinach i jak szybko odpowiadasz. */
    replyTime: '[CZAS ODPOWIEDZI, np. tego samego dnia do 20:00]',
  },

  /** Administrator danych w polityce prywatności. */
  business: {
    legalName: '[NAZWA FIRMY LUB IMIĘ I NAZWISKO]',
    address: '[ADRES DO KORESPONDENCJI]',
    taxId: '[NIP]',
  },

  location: {
    name: 'Kompleks Narciarski Kopa',
    officialName: 'Karpacz Ski Arena',
    city: 'Karpacz',
    postalCode: '58-540',
    region: 'dolnośląskie',
    country: 'PL',
    website: 'https://karpaczskiarena.pl/',
    mapUrl: 'https://www.google.com/maps/search/?api=1&query=Karpacz+Ski+Arena+Kopa',
    /** Gdzie dokładnie spotykasz się z uczniami. */
    meetingPoint: '[PUNKT SPOTKANIA, np. dolna stacja kolei Zbyszek]',
  },

  form: {
    /**
     * Adres przyjmujący POST z formularza, np. „https://formspree.io/f/xxxxxxx”
     * albo własna trasa API. Pusty = tryb testowy: formularz sprawdza dane, ale nic nie wysyła.
     */
    endpoint: '',
  },

  /** Zasady odwoływania. PROPOZYCJA: potwierdź przed publikacją. */
  cancellation: { freeHoursBefore: 24 },

  /** Najmłodszy wiek ucznia. PROPOZYCJA: potwierdź przed publikacją. */
  minChildAge: 4,

  /**
   * Ceny w złotych. null = „[CENA] zł” w wersji roboczej
   * i „wycena indywidualna” po publikacji.
   */
  prices: {
    hour1: null as number | null,
    hour2: null as number | null,
    halfDay: null as number | null,
    fullDay: null as number | null,
    kids: null as number | null,
    family: null as number | null,
    sport: null as number | null,
  },

  /** Kariera: uzupełnij latami i nazwami, które można potwierdzić. */
  career: {
    racing: '[LATA STARTÓW, KLUB, NAJWAŻNIEJSZE WYNIKI]',
    austria: '[SZKÓŁKI I OŚRODKI W AUSTRII, LATA]',
    poland: '[SZKÓŁKI W POLSCE, LATA]',
  },

  /**
   * Zdjęcia: wrzuć plik do src/assets/foto/ pod podaną nazwą (.jpg, .png lub .webp).
   * Strona sama go znajdzie, zoptymalizuje i podmieni miejsce zastępcze.
   * Brakujące zdjęcia po publikacji nie są pokazywane.
   */
  photos: {
    portrait: {
      file: 'portret',
      alt: 'Instruktor narciarstwa na stoku Kopy w Karpaczu',
      framing: 'Pion 4:5. Od pasa w górę, gogle na kasku, twarz w świetle, w tle stok Kopy.',
      ratio: '4 / 5',
    },
    gear: {
      file: 'sprzet',
      alt: 'Dopasowywanie buta narciarskiego przed lekcją',
      framing: 'Poziom 3:2. Zbliżenie na dłonie i klamry buta, obok narty i kask. Bez logotypów na pierwszym planie.',
      ratio: '3 / 2',
    },
    dzieci: {
      file: 'dzieci',
      alt: 'Dziecko w kasku uczy się pierwszych skrętów z instruktorem',
      framing: 'Poziom 3:2. Aparat na wysokości oczu dziecka, instruktor obok. Potrzebna zgoda rodziców na publikację.',
      ratio: '3 / 2',
    },
    dorosli: {
      file: 'dorosli',
      alt: 'Dorosły uczeń ćwiczy skręt na łagodnym stoku',
      framing: 'Poziom 3:2. Uczeń w skręcie, instruktor kilka metrów niżej, widoczna szerokość stoku.',
      ratio: '3 / 2',
    },
    technika: {
      file: 'technika',
      alt: 'Narciarz w skręcie carvingowym na przygotowanej trasie',
      framing: 'Poziom 3:2. Z dołu stoku, narta na krawędzi, śnieg spod nart, krótki czas naświetlania (1/1000 s).',
      ratio: '3 / 2',
    },
    sport: {
      file: 'sport',
      alt: 'Przejazd treningowy między tyczkami slalomowymi',
      framing: 'Poziom 3:2. Moment mijania tyczki, sylwetka z boku, ostrość na zawodniku.',
      ratio: '3 / 2',
    },
  },

  /** Krótki film (np. analiza przejazdu). Link do YouTube/Vimeo; pusty = sekcja ukryta po publikacji. */
  video: {
    url: '',
    title: 'Analiza przejazdu krok po kroku',
    framing: '30–60 s, poziomo. Przejazd ucznia w zwolnieniu, potem ten sam skręt po poprawce.',
  },
};

export type PhotoKey = keyof typeof instructor.photos;
export type PriceKey = keyof typeof instructor.prices;
