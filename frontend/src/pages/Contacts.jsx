import { Link, router, useForm, usePage } from '@inertiajs/react';
import { useState } from 'react';
import ActionForm from '../components/ActionForm';
import { EmptyState, ErrorAlert, SuccessAlert } from '../components/Alerts';
import AppLayout, { PageHeading } from '../components/AppLayout';
import Drawer, { DrawerFooter } from '../components/Drawer';
import Pagination from '../components/Pagination';
import useDrawerForm, { SUBMIT_OPTIONS } from '../components/useDrawerForm';
import { maskTaxId, onlyDigits } from '../lib/masks';

const PAGE_TITLES = { customer: 'Clientes', supplier: 'Fornecedores' };
const FORM_TITLES = { customer: 'cliente', supplier: 'fornecedor' };
const CONTACT_FIELDS = [
  'person_type',
  'name',
  'trade_name',
  'tax_id',
  'email',
  'phone',
  'postal_code',
  'street',
  'address_number',
  'complement',
  'district',
  'city',
  'state',
  'notes',
];

function contactDefaults(filled) {
  return {
    ...Object.fromEntries(CONTACT_FIELDS.map((name) => [name, filled[name] ?? ''])),
    person_type: filled.person_type || 'individual',
    is_customer: filled.is_customer === 'true',
    is_supplier: filled.is_supplier === 'true',
  };
}

function usePostalCodeLookup(form) {
  const [status, setStatus] = useState('O endereço será consultado ao sair deste campo.');
  const [busy, setBusy] = useState(false);

  const lookup = async () => {
    const cep = onlyDigits(form.data.postal_code);
    if (cep.length !== 8) return;
    setStatus('Consultando CEP…');
    setBusy(true);
    try {
      const response = await fetch(`/contacts/postal-code?cep=${encodeURIComponent(cep)}`, {
        headers: { Accept: 'application/json' },
        credentials: 'same-origin',
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.message || 'Não foi possível consultar o CEP.');
      form.setData((data) => ({
        ...data,
        postal_code: result.postal_code || data.postal_code,
        street: result.street || data.street,
        district: result.district || data.district,
        city: result.city || data.city,
        state: result.state || data.state,
      }));
      setStatus('Endereço preenchido pelo CEP. Você pode revisar os dados.');
    } catch (error) {
      setStatus(error.message || 'Consulta indisponível; preencha o endereço manualmente.');
    } finally {
      setBusy(false);
    }
  };

  return { status, busy, lookup };
}

export default function Contacts({
  contacts,
  pagination,
  role,
  status,
  form: filled,
  editing,
  message,
  errors,
}) {
  const { auth } = usePage().props;
  const pageTitle = PAGE_TITLES[role] ?? 'Clientes e fornecedores';
  const formTitle = FORM_TITLES[role] ?? 'contato';
  const active = role === 'all' ? 'contacts' : `${role}s`;
  const form = useForm(contactDefaults(filled));
  const drawer = useDrawerForm(form, { initiallyOpen: editing || Boolean(errors.form) });
  const postalCode = usePostalCodeLookup(form);
  const [filters, setFilters] = useState({ role, status });
  const filterQuery = `role=${encodeURIComponent(role)}&status=${encodeURIComponent(status)}`;

  const close = async () => {
    const closed = await drawer.closeDrawer();
    if (closed && editing) router.visit(`/contacts?${filterQuery}`, { preserveScroll: true });
  };

  const submit = (event) => {
    event.preventDefault();
    form.transform((data) => ({ ...data, role, status }));
    form.post(editing ? `/contacts/${filled.id}/update` : '/contacts', SUBMIT_OPTIONS);
  };

  const applyFilters = (event) => {
    event.preventDefault();
    router.get('/contacts', filters, { preserveScroll: true });
  };

  const field = (name) => ({
    name,
    value: form.data[name],
    onChange: (event) => form.setData(name, event.target.value),
  });

  return (
    <AppLayout title={pageTitle} active={active} section={pageTitle}>
      <PageHeading
        eyebrow="GESTÃO · RELACIONAMENTOS"
        title={pageTitle}
        description="Cadastre pessoas e empresas uma vez e use os contatos nos títulos."
      >
        {auth.can_write && (
          <button
            className="btn btn-primary"
            type="button"
            aria-haspopup="dialog"
            aria-controls="contact-drawer"
            aria-expanded={drawer.open}
            onClick={drawer.openDrawer}
          >
            ＋ Novo {formTitle}
          </button>
        )}
      </PageHeading>
      <SuccessAlert message={message} />
      {!drawer.open && <ErrorAlert message={errors.form} />}
      <article className="panel-card transactions-table-card">
        <div className="panel-heading">
          <div>
            <h3>Contatos cadastrados</h3>
            <p>Um contato pode ser cliente e fornecedor ao mesmo tempo.</p>
          </div>
          <span className="step-count">{contacts.length} contato(s)</span>
        </div>
        <form method="get" action="/contacts" className="title-filters mb-3" onSubmit={applyFilters}>
          <div>
            <label className="form-label" htmlFor="contact-role">
              Perfil
            </label>
            <select
              className="form-select"
              id="contact-role"
              name="role"
              value={filters.role}
              onChange={(event) => setFilters({ ...filters, role: event.target.value })}
            >
              <option value="all">Todos</option>
              <option value="customer">Clientes</option>
              <option value="supplier">Fornecedores</option>
            </select>
          </div>
          <div>
            <label className="form-label" htmlFor="contact-status">
              Situação
            </label>
            <select
              className="form-select"
              id="contact-status"
              name="status"
              value={filters.status}
              onChange={(event) => setFilters({ ...filters, status: event.target.value })}
            >
              <option value="all">Todas</option>
              <option value="active">Ativos</option>
              <option value="inactive">Inativos</option>
            </select>
          </div>
          <div className="title-filter-actions">
            <button className="btn btn-primary" type="submit">
              Filtrar
            </button>
            <Link className="btn btn-outline-secondary" href="/contacts">
              Limpar
            </Link>
          </div>
        </form>
        {contacts.length ? (
          <>
            <div className="table-responsive">
              <table className="table align-middle">
                <thead>
                  <tr>
                    <th>Contato</th>
                    <th>Documento / contato</th>
                    <th>Perfil</th>
                    <th>Situação</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {contacts.map((contact) => (
                    <tr key={contact.id}>
                      <td>
                        <strong>{contact.trade_name || contact.name}</strong>
                        {contact.trade_name && (
                          <small className="d-block text-secondary">{contact.name}</small>
                        )}
                        <small className="d-block text-secondary">
                          {contact.person_type === 'company' ? 'Pessoa jurídica' : 'Pessoa física'}
                        </small>
                      </td>
                      <td>
                        {contact.tax_id}
                        <small className="d-block text-secondary">
                          {contact.email || contact.phone || 'Sem contato informado'}
                        </small>
                      </td>
                      <td>
                        {contact.is_customer && contact.is_supplier
                          ? 'Cliente · Fornecedor'
                          : contact.is_customer
                            ? 'Cliente'
                            : 'Fornecedor'}
                      </td>
                      <td>
                        <span
                          className={`badge ${contact.is_active ? 'text-bg-success' : 'text-bg-secondary'}`}
                        >
                          {contact.is_active ? 'Ativo' : 'Inativo'}
                        </span>
                      </td>
                      <td>
                        {auth.can_write && (
                          <div className="d-flex gap-2">
                            <Link
                              className="btn btn-sm btn-outline-primary"
                              href={`/contacts/${contact.id}/edit?${filterQuery}`}
                              preserveScroll
                            >
                              Editar
                            </Link>
                            <ActionForm
                              action={`/contacts/${contact.id}/active`}
                              data={{ role, status, is_active: contact.is_active ? 'false' : 'true' }}
                              buttonClassName={`btn btn-sm ${contact.is_active ? 'btn-outline-secondary' : 'btn-outline-success'}`}
                            >
                              {contact.is_active ? 'Inativar' : 'Reativar'}
                            </ActionForm>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination pagination={pagination} />
          </>
        ) : (
          <EmptyState icon="♙" title="Nenhum contato encontrado">
            Cadastre um cliente ou fornecedor para selecionar nos títulos.
          </EmptyState>
        )}
      </article>

      <Drawer
        id="contact-drawer"
        open={drawer.open}
        onRequestClose={close}
        eyebrow={pageTitle.toUpperCase()}
        title={editing ? 'Editar contato' : `Novo ${formTitle}`}
        description="Preencha os dados principais do relacionamento."
      >
        <form
          method="post"
          action={editing ? `/contacts/${filled.id}/update` : '/contacts'}
          className="movement-drawer-form"
          onSubmit={submit}
        >
          <ErrorAlert message={form.errors.form} className="mx-4 mt-3 mb-0" />
          <div className="drawer-form-fields">
            <div>
              <label className="form-label" htmlFor="contact-person-type">
                Tipo de pessoa
              </label>
              <select className="form-select" id="contact-person-type" {...field('person_type')}>
                <option value="individual">Pessoa física</option>
                <option value="company">Pessoa jurídica</option>
              </select>
            </div>
            <div>
              <label className="form-label" htmlFor="contact-name">
                {form.data.person_type === 'company' ? 'Razão social' : 'Nome completo'}
              </label>
              <input className="form-control" id="contact-name" maxLength={150} required {...field('name')} />
            </div>
            <div>
              <label className="form-label" htmlFor="contact-trade-name">
                Nome fantasia
              </label>
              <input className="form-control" id="contact-trade-name" maxLength={150} {...field('trade_name')} />
            </div>
            <div>
              <label className="form-label" htmlFor="contact-tax-id">
                CPF/CNPJ
              </label>
              <input
                className="form-control"
                id="contact-tax-id"
                maxLength={20}
                inputMode="numeric"
                placeholder="000.000.000-00 ou 00.000.000/0000-00"
                {...field('tax_id')}
                onChange={(event) => form.setData('tax_id', maskTaxId(event.target.value))}
              />
            </div>
            <fieldset>
              <legend className="form-label fs-6">Perfil do contato</legend>
              <div className="d-flex gap-4">
                <div className="form-check">
                  <input
                    className="form-check-input"
                    type="checkbox"
                    id="contact-is-customer"
                    name="is_customer"
                    checked={form.data.is_customer}
                    onChange={(event) => form.setData('is_customer', event.target.checked)}
                  />
                  <label className="form-check-label" htmlFor="contact-is-customer">
                    Cliente
                  </label>
                </div>
                <div className="form-check">
                  <input
                    className="form-check-input"
                    type="checkbox"
                    id="contact-is-supplier"
                    name="is_supplier"
                    checked={form.data.is_supplier}
                    onChange={(event) => form.setData('is_supplier', event.target.checked)}
                  />
                  <label className="form-check-label" htmlFor="contact-is-supplier">
                    Fornecedor
                  </label>
                </div>
              </div>
              <small className="form-text">Selecione um ou os dois perfis.</small>
            </fieldset>
            <div className="drawer-date-grid">
              <div>
                <label className="form-label" htmlFor="contact-email">
                  E-mail
                </label>
                <input
                  className="form-control"
                  id="contact-email"
                  type="email"
                  maxLength={254}
                  {...field('email')}
                />
              </div>
              <div>
                <label className="form-label" htmlFor="contact-phone">
                  Telefone
                </label>
                <input className="form-control" id="contact-phone" maxLength={40} {...field('phone')} />
              </div>
            </div>
            <div>
              <strong className="form-label d-block">
                Endereço principal <small className="text-secondary fw-normal">(opcional)</small>
              </strong>
            </div>
            <div className="drawer-date-grid">
              <div>
                <label className="form-label" htmlFor="contact-postal-code">
                  CEP
                </label>
                <input
                  className="form-control"
                  id="contact-postal-code"
                  inputMode="numeric"
                  maxLength={9}
                  aria-describedby="postal-code-status"
                  aria-busy={postalCode.busy}
                  onBlur={postalCode.lookup}
                  {...field('postal_code')}
                />
                <small className="form-text" id="postal-code-status" aria-live="polite">
                  {postalCode.status}
                </small>
              </div>
              <div>
                <label className="form-label" htmlFor="contact-state">
                  UF
                </label>
                <input className="form-control" id="contact-state" maxLength={2} {...field('state')} />
              </div>
            </div>
            <div>
              <label className="form-label" htmlFor="contact-street">
                Logradouro
              </label>
              <input className="form-control" id="contact-street" maxLength={160} {...field('street')} />
            </div>
            <div className="drawer-date-grid">
              <div>
                <label className="form-label" htmlFor="contact-address-number">
                  Número
                </label>
                <input
                  className="form-control"
                  id="contact-address-number"
                  maxLength={20}
                  {...field('address_number')}
                />
              </div>
              <div>
                <label className="form-label" htmlFor="contact-complement">
                  Complemento
                </label>
                <input
                  className="form-control"
                  id="contact-complement"
                  maxLength={100}
                  {...field('complement')}
                />
              </div>
            </div>
            <div className="drawer-date-grid">
              <div>
                <label className="form-label" htmlFor="contact-district">
                  Bairro
                </label>
                <input className="form-control" id="contact-district" maxLength={100} {...field('district')} />
              </div>
              <div>
                <label className="form-label" htmlFor="contact-city">
                  Cidade
                </label>
                <input className="form-control" id="contact-city" maxLength={100} {...field('city')} />
              </div>
            </div>
            <div>
              <label className="form-label" htmlFor="contact-notes">
                Observações
              </label>
              <textarea className="form-control" id="contact-notes" rows={3} {...field('notes')} />
            </div>
          </div>
          <DrawerFooter
            note="O contato pode ser selecionado nos títulos a pagar e receber."
            onCancel={close}
          >
            <button className="btn btn-primary" type="submit" disabled={form.processing}>
              {editing ? 'Salvar alterações' : 'Adicionar contato'}
            </button>
          </DrawerFooter>
        </form>
      </Drawer>
    </AppLayout>
  );
}
