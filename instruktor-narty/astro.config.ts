import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
import tailwindcss from '@tailwindcss/vite';
import { instructor } from './src/config/instructor';

export default defineConfig({
  site: instructor.siteUrl,
  integrations: [sitemap({ filter: (page) => !page.includes('/polityka-prywatnosci/') })],
  build: { inlineStylesheets: 'always' },
  vite: { plugins: [tailwindcss()] },
});
