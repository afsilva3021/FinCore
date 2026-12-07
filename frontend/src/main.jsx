import 'bootstrap/dist/css/bootstrap.min.css';
import '@fortawesome/fontawesome-free/css/fontawesome.min.css';
import '@fortawesome/fontawesome-free/css/solid.min.css';
import './styles/app.css';
import './styles/progress.css';

import { createInertiaApp, router } from '@inertiajs/react';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { ConfirmProvider } from './components/ConfirmProvider';
import { rememberCsrf, withCsrfHeader } from './lib/csrf';

const pages = import.meta.glob('./pages/**/*.jsx');

createInertiaApp({
  id: 'app',
  resolve: async (name) => {
    const load = pages[`./pages/${name}.jsx`];
    if (!load) throw new Error(`Página React não encontrada: ${name}`);
    return (await load()).default;
  },
  title: (title) => (title ? `${title} · FinCore` : 'FinCore'),
  defaults: {
    // Toda visita do Inertia leva o token CSRF da sessão (validado no servidor).
    visitOptions: (_href, options) => ({ headers: withCsrfHeader(options.headers) }),
  },
  progress: { color: '#2f80ed', delay: 200, includeCSS: false, showSpinner: false },
  setup({ el, App, props }) {
    rememberCsrf(props.initialPage?.props?.csrf);
    createRoot(el).render(
      <StrictMode>
        <ConfirmProvider>
          <App {...props} />
        </ConfirmProvider>
      </StrictMode>,
    );
  },
});

router.on('navigate', (event) => rememberCsrf(event.detail.page.props.csrf));
