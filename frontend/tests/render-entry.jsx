// Renderiza uma página do Inertia no servidor (sem navegador) para o teste de fumaça.
import { createInertiaApp } from '@inertiajs/react';
import { renderToString } from 'react-dom/server';
import { ConfirmProvider } from '../src/components/ConfirmProvider';

const pages = import.meta.glob('../src/pages/**/*.jsx', { eager: true });

export function renderPage(page) {
  return createInertiaApp({
    page,
    render: renderToString,
    resolve: (name) => {
      const module = pages[`../src/pages/${name}.jsx`];
      if (!module) throw new Error(`Página não encontrada: ${name}`);
      return module.default;
    },
    setup: ({ App, props }) => (
      <ConfirmProvider>
        <App {...props} />
      </ConfirmProvider>
    ),
  });
}
