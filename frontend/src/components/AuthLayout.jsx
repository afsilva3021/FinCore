import { Head, Link, usePage } from '@inertiajs/react';
import { useEffect } from 'react';
import { rememberCsrf } from '../lib/csrf';

export default function AuthLayout({ title, eyebrow, heading, text, note, cardClassName = '', children }) {
  const { csrf } = usePage().props;
  rememberCsrf(csrf);

  useEffect(() => {
    document.body.classList.add('auth-body');
    document.body.classList.remove('is-readonly');
    return () => document.body.classList.remove('auth-body');
  }, []);

  return (
    <main className="auth-shell">
      <Head title={title} />
      <section className="auth-brand-panel">
        <Link className="brand brand-light" href="/">
          <span className="brand-mark">F</span>
          <span>FinCore</span>
        </Link>
        <div className="auth-brand-copy">
          <span className="eyebrow">{eyebrow}</span>
          <h1>{heading}</h1>
          <p>{text}</p>
        </div>
        <div className="brand-orbit orbit-one" />
        <div className="brand-orbit orbit-two" />
        <small>{note}</small>
      </section>
      <section className="auth-form-panel">
        <div className="auth-mobile-brand">
          <Link className="brand" href="/">
            <span className="brand-mark">F</span>
            <span>FinCore</span>
          </Link>
        </div>
        <div className={`auth-card ${cardClassName}`}>{children}</div>
        <footer className="auth-legal">
          © 2026 FinCore <span>Ambiente de demonstração</span>
        </footer>
      </section>
    </main>
  );
}
