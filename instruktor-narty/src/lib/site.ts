import { instructor as i, type PriceKey } from '@/config/instructor';

/** Czy wartość jest nieuzupełnionym znacznikiem „[…]”. */
export const isTodo = (value: string) => /^\[.*\]$/.test(value.trim());

export const formEndpoint: string = import.meta.env.PUBLIC_FORM_ENDPOINT || i.form.endpoint;

/** Bez numeru przyciski kontaktu prowadzą do formularza, żeby nie dzwonić donikąd. */
export const phoneHref = isTodo(i.contact.phoneE164) ? '/#rezerwacja' : `tel:${i.contact.phoneE164}`;
export const whatsappHref = isTodo(i.contact.whatsapp)
  ? '/#rezerwacja'
  : `https://wa.me/${i.contact.whatsapp}?text=${encodeURIComponent(i.contact.whatsappMessage)}`;

export function priceLabel(key: PriceKey): string {
  const price = i.prices[key];
  if (price !== null) return `${price.toLocaleString('pl-PL')} zł`;
  return i.published ? 'wycena indywidualna' : '[CENA] zł';
}

/** Lista wymaganych danych, których jeszcze brakuje. */
export function missingData(): string[] {
  const missing: string[] = [];
  const walk = (value: unknown, path: string) => {
    if (typeof value === 'string' && isTodo(value)) missing.push(path);
    else if (value && typeof value === 'object') {
      for (const [key, child] of Object.entries(value)) walk(child, path ? `${path}.${key}` : key);
    }
  };
  walk(i, '');
  if (i.siteUrl.includes('example.com')) missing.push('siteUrl');
  if (!formEndpoint) missing.push('form.endpoint');
  return missing;
}

/** Nie pozwala opublikować strony ze znacznikami. Wywoływane przy każdym buildzie. */
export function assertReady(): void {
  if (!i.published) return;
  const missing = missingData();
  if (missing.length) {
    throw new Error(
      `published: true, ale w src/config/instructor.ts brakuje danych:\n- ${missing.join('\n- ')}`,
    );
  }
}
