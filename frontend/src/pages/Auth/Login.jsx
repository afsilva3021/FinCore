import { Link, useForm } from '@inertiajs/react';
import { useState } from 'react';
import { ErrorAlert } from '../../components/Alerts';
import AuthLayout from '../../components/AuthLayout';
import PasswordInput from '../../components/PasswordInput';

export default function Login({ csrf, registration_open: registrationOpen = true }) {
  const form = useForm({ email: '', password: '' });
  const [validated, setValidated] = useState(false);

  const submit = (event) => {
    event.preventDefault();
    setValidated(true);
    if (!event.currentTarget.checkValidity()) return;
    form.transform((data) => ({ ...data, csrf }));
    form.post('/login', { onError: () => form.reset('password') });
  };

  return (
    <AuthLayout
      title="Entrar"
      eyebrow="FINANÇAS COM CLAREZA"
      heading={
        <>
          Suas finanças,
          <br />
          <em>em equilíbrio.</em>
        </>
      }
      text="Organize receitas, despesas e contas em um só lugar."
      note="Gestão financeira para decisões melhores."
    >
      <span className="eyebrow text-primary">BEM-VINDO DE VOLTA</span>
      <h2>Acesse sua conta</h2>
      <p className="text-secondary mb-4">Entre para acompanhar sua organização financeira.</p>
      <ErrorAlert message={form.errors.form} />
      <form
        method="post"
        action="/login"
        className={`needs-validation${validated ? ' was-validated' : ''}`}
        noValidate
        onSubmit={submit}
      >
        <div className="mb-3">
          <label htmlFor="email" className="form-label">
            E-mail
          </label>
          <input
            className="form-control form-control-lg"
            type="email"
            name="email"
            id="email"
            autoComplete="email"
            required
            value={form.data.email}
            onChange={(event) => form.setData('email', event.target.value)}
          />
        </div>
        <div className="mb-2">
          <label htmlFor="password" className="form-label">
            Senha
          </label>
          <PasswordInput
            groupClassName="input-group-lg"
            name="password"
            id="password"
            autoComplete="current-password"
            required
            value={form.data.password}
            onChange={(event) => form.setData('password', event.target.value)}
          />
        </div>
        <button className="btn btn-primary btn-lg w-100 mt-4" type="submit" disabled={form.processing}>
          {form.processing ? 'Entrando…' : 'Entrar'} <span aria-hidden="true">→</span>
        </button>
      </form>
      <p className="auth-footnote">
        {registrationOpen ? (
          <>
            Ainda não tem uma conta? <Link href="/register">Criar conta</Link>
          </>
        ) : (
          'Ainda não tem acesso? Peça a um proprietário da organização.'
        )}
      </p>
    </AuthLayout>
  );
}
