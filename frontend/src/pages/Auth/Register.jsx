import { Link, useForm } from '@inertiajs/react';
import { useEffect, useRef, useState } from 'react';
import { ErrorAlert } from '../../components/Alerts';
import AuthLayout from '../../components/AuthLayout';
import PasswordInput from '../../components/PasswordInput';
import { passwordIsStrong } from '../../lib/password';

export default function Register({ csrf, form: filled = {}, password_rules: passwordRules }) {
  const form = useForm({
    full_name: filled.full_name ?? '',
    organization: filled.organization ?? '',
    email: filled.email ?? '',
    password: '',
    password_confirm: '',
  });
  const [validated, setValidated] = useState(false);
  const passwordRef = useRef(null);
  const confirmRef = useRef(null);

  const weakPassword =
    form.data.password !== '' &&
    !passwordIsStrong(form.data.password, {
      email: form.data.email,
      fullName: form.data.full_name,
    });
  const mismatch = form.data.password_confirm !== form.data.password;

  useEffect(() => {
    passwordRef.current?.setCustomValidity(weakPassword ? 'Senha fraca' : '');
    confirmRef.current?.setCustomValidity(mismatch ? 'Senhas diferentes' : '');
  }, [weakPassword, mismatch]);

  const field = (name) => ({
    id: name,
    name,
    value: form.data[name],
    onChange: (event) => form.setData(name, event.target.value),
  });

  const submit = (event) => {
    event.preventDefault();
    setValidated(true);
    if (!event.currentTarget.checkValidity()) return;
    form.transform((data) => ({ ...data, csrf }));
    form.post('/register', { onError: () => form.reset('password', 'password_confirm') });
  };

  return (
    <AuthLayout
      title="Criar conta"
      eyebrow="COMECE POR AQUI"
      heading={
        <>
          Uma visão clara
          <br />
          <em>do seu dinheiro.</em>
        </>
      }
      text="Crie seu espaço de trabalho e comece a organizar as finanças."
      note="Seus dados ficam isolados por organização."
      cardClassName="auth-card-wide auth-card-register"
    >
      <span className="eyebrow text-primary">NOVO ESPAÇO</span>
      <h2>Crie sua conta</h2>
      <p className="text-secondary mb-4">Comece com seus dados e o nome da organização.</p>
      <ErrorAlert message={form.errors.form} />
      <form
        method="post"
        action="/register"
        className={`needs-validation${validated ? ' was-validated' : ''}`}
        noValidate
        onSubmit={submit}
      >
        <div className="mb-3">
          <label className="form-label" htmlFor="full_name">
            Seu nome
          </label>
          <input
            className="form-control"
            autoComplete="name"
            placeholder="Como podemos chamar você?"
            required
            {...field('full_name')}
          />
          <div className="invalid-feedback">Informe seu nome.</div>
        </div>
        <div className="mb-3">
          <label className="form-label" htmlFor="organization">
            Organização
          </label>
          <input
            className="form-control"
            autoComplete="organization"
            placeholder="Nome da empresa ou organização"
            required
            {...field('organization')}
          />
          <div className="invalid-feedback">Informe o nome da organização.</div>
        </div>
        <div className="mb-3">
          <label className="form-label" htmlFor="email">
            E-mail
          </label>
          <input
            className="form-control"
            type="email"
            autoComplete="email"
            placeholder="nome@empresa.com"
            required
            {...field('email')}
          />
          <div className="invalid-feedback">Informe um endereço de e-mail válido.</div>
        </div>
        <div className="mb-3">
          <label className="form-label" htmlFor="password">
            Senha
          </label>
          <PasswordInput
            ref={passwordRef}
            groupClassName="has-validation"
            autoComplete="new-password"
            minLength={12}
            maxLength={128}
            required
            aria-describedby="password-help"
            feedback="A senha não atende aos requisitos abaixo."
            {...field('password')}
          />
          <div className="form-text" id="password-help">
            {passwordRules} Não use seu nome nem o início do seu e-mail.
          </div>
        </div>
        <div className="mb-2">
          <label className="form-label" htmlFor="password_confirm">
            Confirme a senha
          </label>
          <PasswordInput
            ref={confirmRef}
            groupClassName="has-validation"
            autoComplete="new-password"
            maxLength={128}
            required
            feedback="Digite a mesma senha nos dois campos."
            {...field('password_confirm')}
          />
        </div>
        <button className="btn btn-primary btn-lg w-100 mt-4" type="submit" disabled={form.processing}>
          {form.processing ? 'Criando…' : 'Criar conta'} <span aria-hidden="true">→</span>
        </button>
      </form>
      <p className="auth-footnote">
        Já tem uma conta? <Link href="/login">Entrar</Link>
      </p>
    </AuthLayout>
  );
}
