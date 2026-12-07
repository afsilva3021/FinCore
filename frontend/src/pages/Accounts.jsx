import { Link, router, useForm, usePage } from '@inertiajs/react';
import ActionForm from '../components/ActionForm';
import { EmptyState, ErrorAlert } from '../components/Alerts';
import AppLayout, { PageHeading } from '../components/AppLayout';
import Drawer, { DrawerFooter } from '../components/Drawer';
import useDrawerForm, { SUBMIT_OPTIONS } from '../components/useDrawerForm';
import { ACCOUNT_TYPE_LABELS } from '../lib/labels';
import { maskBranch } from '../lib/masks';
import { formatMoney } from '../lib/money';

function accountDefaults(editing, form) {
  const base = editing ?? {};
  const value = (key, fallback = '') => form?.[key] ?? base[key] ?? fallback;
  return {
    bank_name: value('bank_name'),
    name: value('name'),
    bank_code: value('bank_code'),
    branch_number: value('branch_number'),
    account_number: value('account_number'),
    account_type: value('account_type', 'bank'),
    opening_balance: editing ? '' : (form?.opening_balance ?? '0.00'),
  };
}

export default function Accounts({ accounts, editing_account: editing, form: filled, errors }) {
  const { auth } = usePage().props;
  const form = useForm(accountDefaults(editing, filled));
  const drawer = useDrawerForm(form, {
    initiallyOpen: Boolean(editing) || Boolean(errors.form),
  });
  const isBank = form.data.account_type === 'bank';

  const close = async () => {
    const closed = await drawer.closeDrawer();
    if (closed && editing) router.visit('/accounts', { preserveScroll: true });
  };

  const submit = (event) => {
    event.preventDefault();
    const url = editing ? `/accounts/${editing.id}/update` : '/accounts';
    form.post(url, SUBMIT_OPTIONS);
  };

  const field = (name) => ({
    name,
    value: form.data[name],
    onChange: (event) => form.setData(name, event.target.value),
  });

  return (
    <AppLayout title="Contas" active="accounts" section="Bancos e contas">
      <PageHeading
        eyebrow="GESTÃO FINANCEIRA"
        title="Bancos e contas"
        description="Contas financeiras e saldos realizados da sua organização."
      >
        {auth.can_write && (
          <button
            className="btn btn-primary"
            type="button"
            aria-haspopup="dialog"
            aria-controls="account-drawer"
            aria-expanded={drawer.open}
            onClick={drawer.openDrawer}
          >
            + Nova conta bancária
          </button>
        )}
      </PageHeading>
      {!drawer.open && <ErrorAlert message={errors.form} />}
      <article className="panel-card transactions-table-card">
        <div className="panel-heading">
          <div>
            <h3>Contas cadastradas</h3>
            <p>Saldos consideram o saldo inicial e movimentações liquidadas.</p>
          </div>
          <span className="step-count">{accounts.length} conta(s)</span>
        </div>
        {accounts.length ? (
          <div className="table-responsive mt-3">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>Instituição</th>
                  <th>Conta</th>
                  <th>Agência</th>
                  <th>Número da conta</th>
                  <th>Tipo</th>
                  <th>Situação</th>
                  <th className="text-end">Saldo</th>
                  <th>Ações</th>
                </tr>
              </thead>
              <tbody>
                {accounts.map((account) => (
                  <tr key={account.id}>
                    <td>
                      <strong>{account.bank_name || '—'}</strong>
                      {account.bank_code && (
                        <small className="d-block text-secondary">Banco {account.bank_code}</small>
                      )}
                    </td>
                    <td>
                      {account.name}
                      <small className="d-block text-secondary">{account.currency}</small>
                    </td>
                    <td>{account.branch_number || '—'}</td>
                    <td>{account.account_number || '—'}</td>
                    <td>{ACCOUNT_TYPE_LABELS[account.account_type] ?? account.account_type}</td>
                    <td>
                      <span
                        className={`badge ${account.is_active ? 'text-bg-success' : 'text-bg-secondary'}`}
                      >
                        {account.is_active ? 'Ativa' : 'Inativa'}
                      </span>
                    </td>
                    <td className="text-end fw-semibold">{formatMoney(account.balance)}</td>
                    <td>
                      {auth.can_write && (
                        <div className="d-flex gap-2">
                          <Link
                            className="btn btn-sm btn-outline-primary"
                            href={`/accounts/${account.id}/edit`}
                            preserveScroll
                          >
                            Editar
                          </Link>
                          <ActionForm
                            action={`/accounts/${account.id}/active`}
                            data={{ is_active: account.is_active ? 'false' : 'true' }}
                            buttonClassName={`btn btn-sm ${account.is_active ? 'btn-secondary' : 'btn-success'}`}
                          >
                            {account.is_active ? 'Desativar' : 'Ativar'}
                          </ActionForm>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState icon="▤" title="Nenhuma conta cadastrada">
            Cadastre um banco e uma conta financeira para começar.
          </EmptyState>
        )}
      </article>

      <Drawer
        id="account-drawer"
        open={drawer.open}
        onRequestClose={close}
        eyebrow="BANCOS E CONTAS"
        title={editing ? 'Editar conta' : 'Cadastrar conta bancária'}
        description="Informe a instituição e os dados básicos da conta."
      >
        <form
          method="post"
          action={editing ? `/accounts/${editing.id}/update` : '/accounts'}
          className="movement-drawer-form"
          onSubmit={submit}
        >
          <ErrorAlert message={form.errors.form} className="mx-4 mt-3 mb-0" />
          <div className="drawer-form-fields">
            <div>
              <label className="form-label" htmlFor="bank-name">
                Banco ou instituição
              </label>
              <input
                className="form-control"
                id="bank-name"
                maxLength={120}
                placeholder="Ex.: Banco do Brasil"
                {...field('bank_name')}
              />
            </div>
            <div>
              <label className="form-label" htmlFor="account-name">
                Nome da conta
              </label>
              <input
                className="form-control"
                id="account-name"
                maxLength={120}
                placeholder="Ex.: Conta principal"
                required
                {...field('name')}
              />
            </div>
            {isBank && (
              <>
                <div>
                  <label className="form-label" htmlFor="bank-code">
                    Código do banco
                  </label>
                  <input
                    className="form-control"
                    id="bank-code"
                    maxLength={4}
                    inputMode="numeric"
                    pattern="[0-9]{1,4}"
                    placeholder="Ex.: 001"
                    required
                    {...field('bank_code')}
                  />
                </div>
                <div>
                  <label className="form-label" htmlFor="branch-number">
                    Agência (com dígito)
                  </label>
                  <input
                    className="form-control"
                    id="branch-number"
                    maxLength={6}
                    inputMode="numeric"
                    pattern="[0-9]{1,4}-[0-9]"
                    placeholder="0000-0"
                    required
                    {...field('branch_number')}
                    onChange={(event) => form.setData('branch_number', maskBranch(event.target.value))}
                  />
                </div>
                <div>
                  <label className="form-label" htmlFor="account-number">
                    Número da conta
                  </label>
                  <input
                    className="form-control"
                    id="account-number"
                    maxLength={30}
                    placeholder="Ex.: 12345-6"
                    required
                    {...field('account_number')}
                  />
                </div>
              </>
            )}
            <div>
              <label className="form-label" htmlFor="account-type">
                Tipo
              </label>
              <select className="form-select" id="account-type" {...field('account_type')}>
                <option value="bank">Conta bancária</option>
                <option value="cash">Caixa</option>
                <option value="wallet">Carteira</option>
              </select>
            </div>
            {!editing && (
              <div>
                <label className="form-label" htmlFor="opening-balance">
                  Saldo inicial (R$)
                </label>
                <input
                  className="form-control"
                  id="opening-balance"
                  type="number"
                  min="0"
                  step="0.01"
                  {...field('opening_balance')}
                />
              </div>
            )}
          </div>
          <DrawerFooter
            note={
              form.errors.form
                ? 'Corrija os dados e tente salvar novamente.'
                : 'O cadastro é local e não conecta ao banco externo.'
            }
            onCancel={close}
          >
            <button className="btn btn-primary" type="submit" disabled={form.processing}>
              {editing ? 'Salvar alterações' : 'Salvar conta'}
            </button>
          </DrawerFooter>
        </form>
      </Drawer>
    </AppLayout>
  );
}
