import type { APIRoute } from 'astro';

// W wersji roboczej indeksowanie blokuje meta noindex, więc roboty muszą móc wejść na stronę.
export const GET: APIRoute = ({ site }) =>
  new Response(`User-agent: *\nAllow: /\n\nSitemap: ${new URL('sitemap-index.xml', site)}\n`);
