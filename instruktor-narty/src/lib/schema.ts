import { instructor as i } from '@/config/instructor';
import { faq, individual, packages } from '@/data/content';
import type { Level } from '@/data/levels';
import { isTodo } from './site';

const id = (hash: string) => `${i.siteUrl}/#${hash}`;
/** Znaczniki „[…]” nigdy nie trafiają do danych strukturalnych. */
const real = (value: string) => (isTodo(value) ? undefined : value);

const person = {
  '@type': 'Person',
  '@id': id('instruktor'),
  name: real(i.name),
  jobTitle: 'Instruktor narciarstwa alpejskiego',
  description: `Instruktor narciarstwa z ${i.yearsOfExperience}-letnim stażem w Austrii i w Polsce, były zawodnik narciarstwa alpejskiego.`,
  url: i.siteUrl,
  telephone: real(i.contact.phoneE164),
  email: real(i.contact.email),
  knowsAbout: ['narciarstwo alpejskie', 'nauka jazdy na nartach dla dzieci', 'carving', 'trening slalomowy'],
  workLocation: { '@id': id('kopa') },
  hasCredential: {
    '@type': 'EducationalOccupationalCredential',
    name: i.pzn.title,
    identifier: real(i.pzn.licenceNumber),
    recognizedBy: { '@type': 'Organization', name: i.pzn.issuer },
  },
};

const place = {
  '@type': 'SportsActivityLocation',
  '@id': id('kopa'),
  name: `${i.location.name} (${i.location.officialName})`,
  url: i.location.website,
  hasMap: i.location.mapUrl,
  address: {
    '@type': 'PostalAddress',
    addressLocality: i.location.city,
    postalCode: i.location.postalCode,
    addressRegion: i.location.region,
    addressCountry: i.location.country,
  },
};

const service = {
  '@type': 'Service',
  '@id': id('lekcje'),
  name: 'Lekcje narciarstwa w Karpaczu',
  serviceType: 'Nauka jazdy na nartach',
  provider: { '@id': id('instruktor') },
  areaServed: [
    { '@type': 'City', name: 'Karpacz' },
    { '@type': 'Country', name: 'Polska' },
    { '@type': 'Country', name: 'Austria' },
  ],
  hasOfferCatalog: {
    '@type': 'OfferCatalog',
    name: 'Lekcje i pakiety',
    itemListElement: [...individual, ...packages].map((offer) => ({
      '@type': 'Offer',
      name: offer.name,
      description: offer.text,
      ...(i.prices[offer.key] !== null && { price: i.prices[offer.key], priceCurrency: 'PLN' }),
    })),
  },
};

const graph = (...nodes: object[]) => ({ '@context': 'https://schema.org', '@graph': nodes });

export const homeSchema = graph(person, place, service, {
  '@type': 'FAQPage',
  mainEntity: faq.map(({ q, a }) => ({
    '@type': 'Question',
    name: q,
    acceptedAnswer: { '@type': 'Answer', text: a },
  })),
});

export const levelSchema = (level: Level) =>
  graph(person, place, {
    '@type': 'Service',
    name: level.name,
    description: level.metaDescription,
    serviceType: 'Nauka jazdy na nartach',
    url: `${i.siteUrl}/nauka/${level.slug}/`,
    provider: { '@id': id('instruktor') },
    areaServed: { '@id': id('kopa') },
  });
