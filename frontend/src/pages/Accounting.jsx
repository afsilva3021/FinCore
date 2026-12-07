import { useForm, usePage } from '@inertiajs/react';
import ActionForm from '../components/ActionForm';
import { EmptyState, ErrorAlert } from '../components/Alerts';
import AppLayout, { PageHeading } from '../components/AppLayout';
import Drawer, { DrawerFooter } from '../components/Drawer';
import Pagination from '../components/Pagination';
import useDrawerForm, { SUBMIT_OPTIONS } from '../components/useDrawerForm';
import { formatDate } from '../lib/dates';
import { LEDGER_TYPE_LABELS } from '../lib/labels';
import { formatMoney } from '../lib/money';

const MAX_LINES = 12;
const emptyLine = () => ({ account_id: '', debit: '', credit: '' });

// O servidor recebe as linhas como account_id_N, debit_N e credit_N (N de 1 a 12).
function flattenLines(lines) {
  return Object.fromEntries(
    lines.flatMap((line, index) => [
      [`account_id_${index + 1}`, line.account_id],
      [`debit_${index + 1}`, line.debit],
      [`credit_${index + 1}`, line.credit],
    ]),
  );
}

function JournalLines({ form, postingAccounts, compact = false }) {
  const updateLine = (index, name, value) => {
    form.setData((data) => ({
      ...data,
      lines: data.lines.map((line, position) => (position === index ? { ...line, [name]: value } : line)),
    }));
  };
  const addLine = () => {
    if (form.data.lines.length >= MAX_LINES) return;
    form.setData((data) => ({ ...data, lines: [...data.lines, emptyLine()] }));
  };
  return (
    <>
      <div className="journal-line-head">
        <span>{compact ? 'Conta analítica' : 'Conta contábil analítica'}</span>
        <span>{compact ? 'Débito' : 'Débito (R$)'}</span>
        <span>{compact ? 'Crédito' : 'Crédito (R$)'}</span>
      </div>
      <div>
        {form.data.lines.map((line, index) => (
          <div className="journal-line" key={index}>
            <select
              className="form-select"
              name={`account_id_${index + 1}`}
              aria-label={`Conta da linha ${index + 1}`}
              value={line.account_id}
              onChange={(event) => updateLine(index, 'account_id', event.target.value)}
            >
              <option value="">Selecione uma conta</option>
              {postingAccounts.map((account) => (
                <option key={account.id} value={account.id}>
                  {account.code} · {account.name}
                </option>
              ))}
            </select>
            <input
              className="form-control"
              name={`debit_${index + 1}`}
              type="number"
              min="0"
              step="0.01"
              aria-label={`Débito linha ${index + 1}`}
              placeholder="0,00"
              value={line.debit}
              onChange={(event) => updateLine(index, 'debit', event.target.value)}
            />
            <input
              className="form-control"
              name={`credit_${index + 1}`}
              type="number"
              min="0"
              step="0.01"
              aria-label={`Crédito linha ${index + 1}`}
              placeholder="0,00"
              value={line.credit}
              onChange={(event) => updateLine(index, 'credit', event.target.value)}
            />
          </div>
        ))}
      </div>
      <button
        className="btn btn-sm btn-outline-secondary mt-2"
        type="button"
        onClick={addLine}
        disabled={form.data.lines.length >= MAX_LINES}
      >
        ＋ Adicionar linha
      </button>
    </>
  );
}

function submitJournal(form, url, action, extra = {}) {
  form.transform((data) => ({
    entry_date: data.entry_date,
    description: data.description,
    action,
    ...extra,
    ...flattenLines(data.lines),
  }));
  form.post(url, SUBMIT_OPTIONS);
}

function DraftEditor({ entry, postingAccounts }) {
  const form = useForm({
    entry_date: entry.entry_date,
    description: entry.description,
    lines: entry.lines.map((line) => ({
      account_id: line.account_id,
      debit: line.debit,
      credit: line.credit,
    })),
  });
  const url = `/accounting/journals/${entry.id}/update`;
  return (
    <details className="draft-editor">
      <summary>Editar linhas do rascunho</summary>
      <form
        method="post"
        action={url}
        onSubmit={(event) => {
          event.preventDefault();
          submitJournal(form, url, event.nativeEvent.submitter?.value ?? 'draft');
        }}
      >
        <label className="form-label" htmlFor={`edit-date-${entry.id}`}>
          Data
        </label>
        <input
          className="form-control mb-2"
          id={`edit-date-${entry.id}`}
          type="date"
          required
          value={form.data.entry_date}
          onChange={(event) => form.setData('entry_date', event.target.value)}
        />
        <label className="form-label" htmlFor={`edit-description-${entry.id}`}>
          Descrição
        </label>
        <input
          className="form-control mb-2"
          id={`edit-description-${entry.id}`}
          maxLength={240}
          required
          value={form.data.description}
          onChange={(event) => form.setData('description', event.target.value)}
        />
        <JournalLines form={form} postingAccounts={postingAccounts} compact />
        <div className="journal-actions gap-2 mt-3">
          <button
            className="btn btn-sm btn-outline-secondary"
            type="submit"
            value="draft"
            disabled={form.processing}
          >
            Salvar rascunho
          </button>
          <button
            className="btn btn-sm btn-outline-success"
            type="submit"
            value="post"
            disabled={form.processing}
          >
            Salvar e efetivar
          </button>
        </div>
      </form>
    </details>
  );
}

function entryStatus(entry) {
  if (entry.is_reversed) return 'Estornado';
  if (entry.is_reversal) return 'Estorno efetivado';
  return entry.status === 'posted' ? 'Efetivado' : 'Rascunho';
}

export default function Accounting({
  idempotency_key: idempotencyKey,
  today,
  accounts,
  entries,
  pagination,
  open_drawer: openDrawer,
  errors,
}) {
  const { auth } = usePage().props;
  const postingAccounts = accounts.filter((account) => !account.is_synthetic);
  const parentAccounts = accounts.filter((account) => account.is_synthetic);

  const accountForm = useForm({ code: '', name: '', account_type: 'asset', account_kind: 'analytic', parent_id: '' });
  const accountDrawer = useDrawerForm(accountForm, { initiallyOpen: openDrawer === 'account' });
  const entryForm = useForm({
    entry_date: today,
    description: '',
    lines: [emptyLine(), emptyLine()],
  });
  const entryDrawer = useDrawerForm(entryForm, { initiallyOpen: openDrawer === 'entry' });
  const parentOptions = parentAccounts.filter(
    (account) => account.account_type === accountForm.data.account_type,
  );
  const drawerOpen = accountDrawer.open || entryDrawer.open;

  const changeLedgerType = (value) => {
    accountForm.setData((data) => ({
      ...data,
      account_type: value,
      parent_id: parentAccounts.some((account) => account.id === data.parent_id && account.account_type === value)
        ? data.parent_id
        : '',
    }));
  };

  const accountField = (name) => ({
    name,
    value: accountForm.data[name],
    onChange: (event) => accountForm.setData(name, event.target.value),
  });

  return (
    <AppLayout title="Contabilidade" active="accounting" section="Contabilidade">
      <PageHeading
        eyebrow="CONTABILIDADE"
        title="Plano de contas e diário"
        description="Lançamentos por partidas dobradas, balanço e histórico de estornos."
      >
        {auth.can_write && (
          <>
            <button
              className="btn btn-outline-secondary"
              type="button"
              aria-haspopup="dialog"
              aria-controls="ledger-account-drawer"
              aria-expanded={accountDrawer.open}
              onClick={accountDrawer.openDrawer}
            >
              ＋ Conta contábil
            </button>
            <button
              className="btn btn-primary"
              type="button"
              aria-haspopup="dialog"
              aria-controls="journal-entry-drawer"
              aria-expanded={entryDrawer.open}
              onClick={entryDrawer.openDrawer}
            >
              ＋ Novo lançamento
            </button>
          </>
        )}
      </PageHeading>
      {!drawerOpen && <ErrorAlert message={errors.form} />}

      <Drawer
        id="ledger-account-drawer"
        open={accountDrawer.open}
        onRequestClose={accountDrawer.requestClose}
        eyebrow="PLANO DE CONTAS"
        title="Cadastrar conta contábil"
        description="Defina código, natureza e posição na hierarquia."
      >
        <form
          method="post"
          action="/accounting/accounts"
          className="movement-drawer-form"
          onSubmit={(event) => {
            event.preventDefault();
            accountForm.post('/accounting/accounts', SUBMIT_OPTIONS);
          }}
        >
          <ErrorAlert message={accountForm.errors.form} className="mx-4 mt-3 mb-0" />
          <div className="drawer-form-fields">
            <div className="row g-2">
              <div className="col-4">
                <label className="form-label" htmlFor="account-code">
                  Código
                </label>
                <input
                  className="form-control"
                  id="account-code"
                  maxLength={32}
                  required
                  placeholder="1.1.01"
                  {...accountField('code')}
                />
              </div>
              <div className="col-8">
                <label className="form-label" htmlFor="ledger-name">
                  Nome
                </label>
                <input
                  className="form-control"
                  id="ledger-name"
                  maxLength={160}
                  required
                  placeholder="Caixa e bancos"
                  {...accountField('name')}
                />
              </div>
            </div>
            <div>
              <label className="form-label" htmlFor="ledger-type">
                Natureza
              </label>
              <select
                className="form-select"
                id="ledger-type"
                name="account_type"
                value={accountForm.data.account_type}
                onChange={(event) => changeLedgerType(event.target.value)}
              >
                {Object.entries(LEDGER_TYPE_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="form-label" htmlFor="account-kind">
                Grupo contábil
              </label>
              <select className="form-select" id="account-kind" {...accountField('account_kind')}>
                <option value="analytic">Analítica — recebe lançamentos</option>
                <option value="synthetic">Sintética — totaliza subcontas</option>
              </select>
            </div>
            <div>
              <label className="form-label" htmlFor="account-parent">
                Conta superior
              </label>
              <select className="form-select" id="account-parent" {...accountField('parent_id')}>
                <option value="">Sem conta superior</option>
                {parentOptions.map((parent) => (
                  <option key={parent.id} value={parent.id}>
                    {parent.code} · {parent.name}
                  </option>
                ))}
              </select>
              <small className="form-text">
                Contas analíticas só podem ficar dentro de grupos sintéticos da mesma natureza.
              </small>
            </div>
          </div>
          <DrawerFooter
            note="Somente contas analíticas recebem lançamentos."
            onCancel={accountDrawer.requestClose}
          >
            <button className="btn btn-primary" type="submit" disabled={accountForm.processing}>
              Adicionar conta
            </button>
          </DrawerFooter>
        </form>
      </Drawer>

      <Drawer
        id="journal-entry-drawer"
        open={entryDrawer.open}
        onRequestClose={entryDrawer.requestClose}
        eyebrow="DIÁRIO CONTÁBIL"
        title="Novo lançamento"
        description="Rascunhos só podem ser efetivados quando débitos e créditos fecharem."
      >
        <ErrorAlert message={entryForm.errors.form} className="mx-4 mt-3 mb-0" />
        {postingAccounts.length < 2 ? (
          <div className="alert alert-info mx-4 mt-3 mb-0">
            Crie ao menos duas contas analíticas para registrar um lançamento.
          </div>
        ) : (
          <form
            method="post"
            action="/accounting/journals"
            className="movement-drawer-form"
            onSubmit={(event) => {
              event.preventDefault();
              submitJournal(
                entryForm,
                '/accounting/journals',
                event.nativeEvent.submitter?.value ?? 'draft',
                { idempotency_key: idempotencyKey },
              );
            }}
          >
            <div className="drawer-form-fields">
              <div className="drawer-date-grid">
                <div>
                  <label className="form-label" htmlFor="journal-date">
                    Data
                  </label>
                  <input
                    className="form-control"
                    id="journal-date"
                    type="date"
                    required
                    value={entryForm.data.entry_date}
                    onChange={(event) => entryForm.setData('entry_date', event.target.value)}
                  />
                </div>
                <div>
                  <label className="form-label" htmlFor="journal-description">
                    Descrição
                  </label>
                  <input
                    className="form-control"
                    id="journal-description"
                    maxLength={240}
                    required
                    placeholder="Ex.: Aporte de capital"
                    value={entryForm.data.description}
                    onChange={(event) => entryForm.setData('description', event.target.value)}
                  />
                </div>
              </div>
              <JournalLines form={entryForm} postingAccounts={postingAccounts} />
              <div className="d-flex justify-content-end align-items-center mt-3">
                <span className="currency-note">Moeda: BRL</span>
              </div>
            </div>
            <DrawerFooter note="Partidas precisam manter débitos e créditos equilibrados.">
              <button
                className="btn btn-outline-secondary"
                type="submit"
                value="draft"
                disabled={entryForm.processing}
              >
                Salvar rascunho
              </button>
              <button className="btn btn-primary" type="submit" value="post" disabled={entryForm.processing}>
                Salvar e efetivar
              </button>
            </DrawerFooter>
          </form>
        )}
      </Drawer>

      <section className="finance-grid accounting-lists mt-4">
        <article className="panel-card finance-list-card">
          <div className="panel-heading">
            <div>
              <h3>Plano de contas</h3>
              <p>Grupos sintéticos totalizam subcontas; lançamentos usam contas analíticas.</p>
            </div>
            <span className="step-count">{accounts.length} conta(s)</span>
          </div>
          {accounts.length ? (
            <div className="table-responsive mt-3">
              <table className="table align-middle">
                <thead>
                  <tr>
                    <th>Código / conta</th>
                    <th>Grupo</th>
                    <th>Natureza</th>
                    <th className="text-end">Saldo normal</th>
                  </tr>
                </thead>
                <tbody>
                  {accounts.map((account) => (
                    <tr key={account.id}>
                      <td>
                        {account.parent_id && <span className="text-secondary me-1">↳</span>}
                        <strong>
                          {account.code} · {account.name}
                        </strong>
                      </td>
                      <td>
                        <span
                          className={`type-pill ${account.is_synthetic ? 'account-kind-synthetic' : 'account-kind-analytic'}`}
                        >
                          {account.is_synthetic ? 'Sintética' : 'Analítica'}
                        </span>
                      </td>
                      <td>{LEDGER_TYPE_LABELS[account.account_type]}</td>
                      <td className="text-end">{formatMoney(account.balance)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState icon="▧" title="Plano de contas vazio">
              Cadastre contas antes de lançar partidas.
            </EmptyState>
          )}
        </article>
        <article className="panel-card finance-list-card">
          <div className="panel-heading">
            <div>
              <h3>Diário contábil</h3>
              <p>Lançamentos efetivados são imutáveis; correções são feitas por estorno.</p>
            </div>
            <span className="step-count">{entries.length} lançamento(s)</span>
          </div>
          {entries.length ? (
            <>
              <div className="journal-list mt-3">
                {entries.map((entry) => (
                  <details className="journal-item" key={entry.id}>
                    <summary>
                      <span className="journal-date">{formatDate(entry.entry_date)}</span>
                      <span className="journal-title">
                        <strong>{entry.description}</strong>
                        <small>
                          {entry.lines.length} linha(s) · Débitos {formatMoney(entry.debit_total)} ·
                          Créditos {formatMoney(entry.credit_total)}
                        </small>
                      </span>
                      <span
                        className={`type-pill ${entry.status === 'posted' ? 'status-settled' : 'status-open'}`}
                      >
                        {entryStatus(entry)}
                      </span>
                    </summary>
                    <div className="journal-detail">
                      <div className="table-responsive">
                        <table className="table table-sm">
                          <thead>
                            <tr>
                              <th>Conta</th>
                              <th className="text-end">Débito</th>
                              <th className="text-end">Crédito</th>
                            </tr>
                          </thead>
                          <tbody>
                            {entry.lines.map((line, index) => (
                              <tr key={index}>
                                <td>
                                  {line.account_code} · {line.account_name}
                                </td>
                                <td className="text-end">{formatMoney(line.debit).replace('R$ ', '')}</td>
                                <td className="text-end">{formatMoney(line.credit).replace('R$ ', '')}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      {auth.can_write && entry.status === 'draft' && (
                        <DraftEditor entry={entry} postingAccounts={postingAccounts} />
                      )}
                      {auth.can_write &&
                        entry.status === 'posted' &&
                        !entry.is_reversed &&
                        !entry.is_reversal && (
                          <div className="journal-actions">
                            <ActionForm
                              action={`/accounting/journals/${entry.id}/reverse`}
                              confirm={{
                                title: 'Confirmar estorno',
                                message: 'Criar um lançamento compensatório de estorno?',
                                confirmText: 'Confirmar estorno',
                              }}
                              buttonClassName="btn btn-sm btn-outline-danger"
                            >
                              Estornar
                            </ActionForm>
                          </div>
                        )}
                    </div>
                  </details>
                ))}
              </div>
              <Pagination pagination={pagination} />
            </>
          ) : (
            <EmptyState icon="≡" title="Nenhum lançamento contábil">
              Crie um lançamento balanceado para iniciar o diário.
            </EmptyState>
          )}
        </article>
      </section>
    </AppLayout>
  );
}
