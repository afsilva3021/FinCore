import { useForm } from '@inertiajs/react';
import { useState } from 'react';
import ActionForm from '../components/ActionForm';
import { ErrorAlert, SuccessAlert } from '../components/Alerts';
import AppLayout, { PageHeading } from '../components/AppLayout';
import Drawer, { DrawerFooter } from '../components/Drawer';
import useDrawerForm, { SUBMIT_OPTIONS } from '../components/useDrawerForm';

function RoleForm({ member, roles }) {
  const [role, setRole] = useState(member.role);
  const form = useForm({ action: 'role', role: member.role });
  const submit = (event) => {
    event.preventDefault();
    form.transform(() => ({ action: 'role', role }));
    form.post(`/members/${member.id}`, SUBMIT_OPTIONS);
  };
  return (
    <form
      method="post"
      action={`/members/${member.id}`}
      className="d-flex gap-2 align-items-center"
      onSubmit={submit}
    >
      <label className="visually-hidden" htmlFor={`role-${member.id}`}>
        Perfil de {member.name}
      </label>
      <select
        className="form-select form-select-sm"
        id={`role-${member.id}`}
        name="role"
        value={role}
        onChange={(event) => setRole(event.target.value)}
      >
        {roles.map(([key, label]) => (
          <option key={key} value={key}>
            {label}
          </option>
        ))}
      </select>
      <button className="btn btn-sm btn-outline-primary" type="submit" disabled={form.processing}>
        Salvar
      </button>
    </form>
  );
}

export default function Members({
  members,
  roles,
  role_descriptions: descriptions,
  password_rules: passwordRules,
  message,
  form: filled,
  errors,
}) {
  const form = useForm({
    full_name: filled.full_name ?? '',
    email: filled.email ?? '',
    password: '',
    role: filled.role ?? 'viewer',
  });
  const drawer = useDrawerForm(form, {
    initiallyOpen: Boolean(errors.form) && filled.email !== undefined,
  });

  const submit = (event) => {
    event.preventDefault();
    form.post('/members', { ...SUBMIT_OPTIONS, onError: () => form.reset('password') });
  };

  const field = (name) => ({
    name,
    value: form.data[name],
    onChange: (event) => form.setData(name, event.target.value),
  });

  return (
    <AppLayout title="Membros" active="members" section="Membros">
      <PageHeading
        eyebrow="GESTÃO"
        title="Membros e perfis"
        description="Defina quem acessa a organização e o que cada pessoa pode fazer."
      >
        <button
          className="btn btn-primary"
          type="button"
          aria-haspopup="dialog"
          aria-controls="member-drawer"
          aria-expanded={drawer.open}
          onClick={drawer.openDrawer}
        >
          ＋ Novo membro
        </button>
      </PageHeading>
      {!drawer.open && <ErrorAlert message={errors.form} />}
      <SuccessAlert message={message} />
      <article className="panel-card transactions-table-card">
        <div className="panel-heading">
          <div>
            <h3>Perfis de acesso</h3>
            <p>
              {roles.map(([key, label], index) => (
                <span key={key}>
                  <strong>{label}:</strong> {descriptions[key]}
                  {index < roles.length - 1 && ' · '}
                </span>
              ))}
            </p>
          </div>
          <span className="step-count">{members.length} membro(s)</span>
        </div>
        <div className="table-responsive mt-3">
          <table className="table align-middle">
            <thead>
              <tr>
                <th>Pessoa</th>
                <th>Perfil</th>
                <th>Situação</th>
                <th className="text-end">Ações</th>
              </tr>
            </thead>
            <tbody>
              {members.map((member) => (
                <tr key={member.id}>
                  <td>
                    <strong>{member.name}</strong>
                    {member.is_me && <span className="badge text-bg-light ms-1">você</span>}
                    <small className="d-block text-secondary">{member.email}</small>
                  </td>
                  <td>
                    <RoleForm key={`${member.id}-${member.role}`} member={member} roles={roles} />
                  </td>
                  <td>
                    {member.is_active ? (
                      <span className="badge text-bg-success">Ativo</span>
                    ) : (
                      <span className="badge text-bg-secondary">Desativado</span>
                    )}
                  </td>
                  <td className="text-end">
                    {member.is_active ? (
                      <ActionForm
                        action={`/members/${member.id}`}
                        data={{ action: 'deactivate' }}
                        confirm={{
                          title: 'Desativar acesso',
                          message: `Desativar o acesso de ${member.name}? O histórico é preservado.`,
                          confirmText: 'Desativar',
                        }}
                        buttonClassName="btn btn-sm btn-outline-danger"
                      >
                        Desativar
                      </ActionForm>
                    ) : (
                      <ActionForm
                        action={`/members/${member.id}`}
                        data={{ action: 'activate' }}
                        buttonClassName="btn btn-sm btn-outline-secondary"
                      >
                        Reativar
                      </ActionForm>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </article>

      <Drawer
        id="member-drawer"
        open={drawer.open}
        onRequestClose={drawer.requestClose}
        eyebrow="MEMBROS"
        title="Adicionar membro"
        description="Se o e-mail já tiver conta, a pessoa só ganha acesso a esta organização e mantém a própria senha."
      >
        <form method="post" action="/members" className="movement-drawer-form" onSubmit={submit}>
          <ErrorAlert message={form.errors.form} className="mx-4 mt-3 mb-0" />
          <div className="drawer-form-fields">
            <div>
              <label className="form-label" htmlFor="member-name">
                Nome
              </label>
              <input className="form-control" id="member-name" maxLength={160} required {...field('full_name')} />
            </div>
            <div>
              <label className="form-label" htmlFor="member-email">
                E-mail
              </label>
              <input
                className="form-control"
                type="email"
                id="member-email"
                maxLength={254}
                required
                {...field('email')}
              />
            </div>
            <div>
              <label className="form-label" htmlFor="member-password">
                Senha inicial
              </label>
              <input
                className="form-control"
                type="password"
                id="member-password"
                autoComplete="new-password"
                maxLength={128}
                {...field('password')}
              />
              <div className="form-text">
                {passwordRules} Entregue a senha à pessoa por um canal seguro.
              </div>
            </div>
            <div>
              <label className="form-label" htmlFor="member-role">
                Perfil
              </label>
              <select className="form-select" id="member-role" {...field('role')}>
                {roles.map(([key, label]) => (
                  <option key={key} value={key}>
                    {label} — {descriptions[key]}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <DrawerFooter note="O perfil pode ser alterado depois." onCancel={drawer.requestClose}>
            <button className="btn btn-primary" type="submit" disabled={form.processing}>
              Adicionar
            </button>
          </DrawerFooter>
        </form>
      </Drawer>
    </AppLayout>
  );
}
