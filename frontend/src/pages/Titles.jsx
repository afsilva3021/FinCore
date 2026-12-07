import { Link, router, useForm, usePage } from '@inertiajs/react';
import { useState } from 'react';
import ActionForm from '../components/ActionForm';
import { ErrorAlert } from '../components/Alerts';
import AppLayout, { PageHeading } from '../components/AppLayout';
import Drawer, { DrawerFooter } from '../components/Drawer';
import Pagination from '../components/Pagination';
import useDrawerForm, { SUBMIT_OPTIONS } from '../components/useDrawerForm';
import { formatDate } from '../lib/dates';
import {
  PARTY_TYPE_LABELS,
  TITLE_FILTER_LABELS,
  TITLE_STATE_LABELS,
  titleStatusClass,
} from '../lib/labels';
import { formatMoney } from '../lib/money';

const TITLE_FIELDS = [
  'description',
  'counterparty_name',
  'party_type',
  'document_number',
  'document_type',
  'document_series',
  'category_id',
  'cost_center',
  'project',
  'amount',
  'account_id',
  'issue_date',
  'due_date',
  'payment_method',
  'payment_terms',
  'installment_count',
  'collection_sent_date',
  'expected_receipt_date',
  'related_reference',
  'charge_reference',
  'beneficiary',
  'barcode',
  'payment_details',
  'approver_reference',
  'attachment_reference',
  'notes',
];

function titleDefaults(filled, { isPayable, today }) {
  const defaults = Object.fromEntries(TITLE_FIELDS.map((name) => [name, filled[name] ?? '']));
  return {
    ...defaults,
    party_type: filled.party_type ?? (isPayable ? 'supplier' : 'customer'),
    issue_date: filled.issue_date ?? today,
    due_date: filled.due_date ?? today,
    payment_method: filled.payment_method ?? 'other',
    payment_terms: filled.payment_terms ?? 'cash',
    installment_count: filled.installment_count ?? '2',
  };
}

function SettlementForm({ title, accounts, paymentMethods, today, isPayable }) {
  const form = useForm({
    amount_applied: title.balance,
    paid_on: today,
    account_id: title.account_id,
    payment_method: title.payment_method,
    discount: '0.00',
    interest: '0.00',
    fine: '0.00',
    fees: '0.00',
    proof_reference: '',
  });

  const submit = (event) => {
    event.preventDefault();
    form.transform((data) => ({ ...data, operation_key: title.operation_key }));
    form.post(`/titles/${title.id}/settlements`, SUBMIT_OPTIONS);
  };

  const field = (name) => ({
    name,
    value: form.data[name],
    onChange: (event) => form.setData(name, event.target.value),
  });
  const adjustment = (name, label) => (
    <div>
      <label htmlFor={`${name}-${title.id}`}>{label}</label>
      <input
        className="form-control"
        id={`${name}-${title.id}`}
        type="number"
        min="0"
        step="0.01"
        {...field(name)}
      />
    </div>
  );

  return (
    <details className="title-settlement">
      <summary>{isPayable ? 'Pagar' : 'Receber'}</summary>
      <form
        method="post"
        action={`/titles/${title.id}/settlements`}
        className="title-settlement-form"
        onSubmit={submit}
      >
        <div className="title-settlement-fields">
          <div>
            <label htmlFor={`amount-${title.id}`}>Valor aplicado (R$)</label>
            <input
              className="form-control"
              id={`amount-${title.id}`}
              type="number"
              min="0.01"
              max={title.balance}
              step="0.01"
              required
              {...field('amount_applied')}
            />
          </div>
          <div>
            <label htmlFor={`paid-on-${title.id}`}>Data do pagamento/recebimento</label>
            <input
              className="form-control"
              id={`paid-on-${title.id}`}
              type="date"
              required
              {...field('paid_on')}
            />
          </div>
          <div>
            <label htmlFor={`account-${title.id}`}>Conta utilizada</label>
            <select className="form-select" id={`account-${title.id}`} required {...field('account_id')}>
              {accounts.map((account) => (
                <option key={account.id} value={account.id}>
                  {account.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor={`method-${title.id}`}>Forma</label>
            <select className="form-select" id={`method-${title.id}`} {...field('payment_method')}>
              {paymentMethods.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          {adjustment('discount', 'Desconto (R$)')}
          {adjustment('interest', 'Juros (R$)')}
          {adjustment('fine', 'Multa (R$)')}
          {adjustment('fees', 'Tarifas (R$)')}
          <div className="title-settlement-wide">
            <label htmlFor={`proof-${title.id}`}>Comprovante (referência/URL)</label>
            <input
              className="form-control"
              id={`proof-${title.id}`}
              maxLength={512}
              placeholder="Link ou referência do comprovante"
              {...field('proof_reference')}
            />
          </div>
        </div>
        <small>
          O valor líquido é lançado no extrato da conta; descontos, juros, multa e tarifas ficam
          rastreados nesta baixa.
        </small>
        <button className="btn btn-primary btn-sm" type="submit" disabled={form.processing}>
          Registrar baixa
        </button>
      </form>
    </details>
  );
}

function TitleFilters({ target, filters }) {
  const [values, setValues] = useState(filters);
  const update = (name) => (event) => setValues((current) => ({ ...current, [name]: event.target.value }));
  const submit = (event) => {
    event.preventDefault();
    const query = Object.fromEntries(Object.entries(values).filter(([, value]) => value));
    router.get(target, query, { preserveScroll: true });
  };
  return (
    <form method="get" action={target} className="title-filters" onSubmit={submit}>
      <div className="title-search-field">
        <label htmlFor="title-search">Descrição ou contato</label>
        <input
          className="form-control"
          type="search"
          id="title-search"
          name="q"
          value={values.q}
          onChange={update('q')}
          placeholder="Buscar título ou pessoa"
        />
      </div>
      <div>
        <label htmlFor="title-status">Situação</label>
        <select
          className="form-select"
          id="title-status"
          name="status"
          value={values.status}
          onChange={update('status')}
        >
          <option value="open">Em aberto</option>
          <option value="partial">Parcial</option>
          <option value="overdue">Vencidos</option>
          <option value="settled">Pago/recebido</option>
          <option value="cancelled">Cancelado</option>
          <option value="all">Todos</option>
        </select>
      </div>
      <div>
        <label htmlFor="due-from">Vencimento de</label>
        <input
          className="form-control"
          type="date"
          id="due-from"
          name="due_from"
          value={values.due_from}
          onChange={update('due_from')}
        />
      </div>
      <div>
        <label htmlFor="due-to">Até</label>
        <input
          className="form-control"
          type="date"
          id="due-to"
          name="due_to"
          value={values.due_to}
          onChange={update('due_to')}
        />
      </div>
      <div className="title-filter-actions">
        <button className="btn btn-primary" type="submit">
          Filtrar
        </button>
        <Link className="btn btn-outline-secondary" href={target}>
          Limpar
        </Link>
      </div>
    </form>
  );
}

export default function Titles({
  title_type: titleType,
  accounts,
  categories,
  counterparties,
  payment_methods: paymentMethods,
  titles,
  pagination,
  summary,
  filters,
  today,
  form: filled,
  errors,
}) {
  const { auth } = usePage().props;
  const isPayable = titleType === 'payable';
  const target = isPayable ? '/payables' : '/receivables';
  const pageTitle = isPayable ? 'Contas a pagar' : 'Contas a receber';
  const form = useForm(titleDefaults(filled, { isPayable, today }));
  const drawer = useDrawerForm(form, {
    initiallyOpen: Boolean(errors.form) && filled.description !== undefined,
  });
  const installments = form.data.payment_terms === 'installment';
  const filtered = filters.q || filters.due_from || filters.due_to;

  const field = (name) => ({
    name,
    value: form.data[name],
    onChange: (event) => form.setData(name, event.target.value),
  });

  const submit = (event) => {
    event.preventDefault();
    form.transform((data) => ({
      ...data,
      installment_count: data.payment_terms === 'installment' ? data.installment_count : '1',
    }));
    form.post(target, SUBMIT_OPTIONS);
  };

  return (
    <AppLayout title={pageTitle} active={isPayable ? 'payables' : 'receivables'} section={pageTitle}>
      <PageHeading
        className="title-page-heading"
        eyebrow="GESTÃO FINANCEIRA · TÍTULOS"
        title={pageTitle}
        description="Cadastre obrigações e recebíveis, acompanhe parcelas e registre baixas."
      >
        {auth.can_write && (
          <button
            className="btn btn-primary"
            type="button"
            aria-haspopup="dialog"
            aria-controls="title-drawer"
            aria-expanded={drawer.open}
            onClick={drawer.openDrawer}
          >
            ＋ Novo título
          </button>
        )}
      </PageHeading>
      {!drawer.open && <ErrorAlert message={errors.form} />}

      <section className="title-summary" aria-label="Resumo dos títulos">
        <article className="title-summary-card">
          <span>Saldo em aberto</span>
          <strong>{summary.open_count}</strong>
          <small>{formatMoney(summary.open_total)}</small>
        </article>
        <article className="title-summary-card title-summary-alert">
          <span>Vencidos</span>
          <strong>{summary.overdue_count}</strong>
          <small>{formatMoney(summary.overdue_total)}</small>
        </article>
        <article className="title-summary-card title-summary-neutral">
          <span>Na lista</span>
          <strong>{summary.title_count}</strong>
          <small>{TITLE_FILTER_LABELS[filters.status] ?? 'Em aberto'}</small>
        </article>
      </section>

      <section className="panel-card title-register-card">
        <div className="title-register-heading">
          <div>
            <h2>Títulos cadastrados</h2>
            <p>Títulos não são transações; a baixa gera uma movimentação no extrato.</p>
          </div>
          <span className="step-count">{summary.title_count} título(s)</span>
        </div>
        <TitleFilters key={`${target}?${new URLSearchParams(filters)}`} target={target} filters={filters} />
        {titles.length ? (
          <>
            <div className="table-responsive title-table-wrap">
              <table className="table align-middle title-table">
                <thead>
                  <tr>
                    <th>Título</th>
                    <th>Pessoa / documento</th>
                    <th>Categoria / conta</th>
                    <th>Emissão / vencimento</th>
                    <th className="text-end">Original</th>
                    <th className="text-end">Saldo</th>
                    <th>Situação</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {titles.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <span className="title-reference">{item.reference}</span>
                        <strong className="d-block title-description">{item.description}</strong>
                        {item.installment_count > 1 && (
                          <small className="d-block text-secondary">
                            Parcela {item.installment_number}/{item.installment_count}
                          </small>
                        )}
                      </td>
                      <td>
                        <strong>{item.counterparty_name}</strong>
                        <small className="d-block text-secondary">
                          {PARTY_TYPE_LABELS[item.party_type]}
                          {item.related_reference && ` · ${item.related_reference}`}
                        </small>
                      </td>
                      <td>
                        {item.category_name || '—'}
                        <small className="d-block text-secondary">{item.account_name}</small>
                      </td>
                      <td>
                        {formatDate(item.issue_date)}
                        <small className="d-block text-secondary">Vence {formatDate(item.due_date)}</small>
                      </td>
                      <td className="text-end fw-semibold">{formatMoney(item.original_amount)}</td>
                      <td className="text-end fw-semibold">{formatMoney(item.balance)}</td>
                      <td>
                        <span className={`type-pill ${titleStatusClass(item.state, item.status)}`}>
                          {TITLE_STATE_LABELS[item.state] ?? item.state}
                        </span>
                      </td>
                      <td className="title-actions-cell">
                        {auth.can_write && item.can_settle && (
                          <SettlementForm
                            title={item}
                            accounts={accounts}
                            paymentMethods={paymentMethods}
                            today={today}
                            isPayable={isPayable}
                          />
                        )}
                        {auth.can_write && item.can_cancel && (
                          <ActionForm
                            action={`/titles/${item.id}/cancel`}
                            confirm={{
                              title: 'Cancelar título',
                              message:
                                'Cancelar este título em aberto? O cancelamento ficará registrado.',
                              confirmText: 'Cancelar título',
                            }}
                            buttonClassName="btn btn-sm btn-outline-danger"
                          >
                            Cancelar
                          </ActionForm>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination pagination={pagination} />
            <div className="title-grid-footer">50 títulos por página · Valores em BRL</div>
          </>
        ) : (
          <div className="finance-empty title-empty">
            <span>{isPayable ? '↘' : '↗'}</span>
            <strong>Nenhum título encontrado</strong>
            <small>
              {filtered
                ? 'Ajuste os filtros ou limpe a busca para consultar outros títulos.'
                : 'Cadastre um título nesta página; ele não será lançado no extrato até haver uma baixa.'}
            </small>
          </div>
        )}
      </section>

      <Drawer
        id="title-drawer"
        className="title-drawer"
        open={drawer.open}
        onRequestClose={drawer.requestClose}
        eyebrow="NOVO TÍTULO"
        title={`Cadastrar ${isPayable ? 'título a pagar' : 'título a receber'}`}
        description="O título fica separado da transação financeira."
      >
        <form method="post" action={target} className="movement-drawer-form" onSubmit={submit}>
          <ErrorAlert message={form.errors.form} className="mx-4 mt-3 mb-0" />
          <div className="drawer-form-fields title-form-fields">
            <div>
              <label className="form-label" htmlFor="title-description">
                Descrição / histórico
              </label>
              <input
                className="form-control"
                id="title-description"
                maxLength={240}
                required
                {...field('description')}
              />
            </div>
            <div className="drawer-date-grid">
              <div>
                <label className="form-label" htmlFor="party-name">
                  {isPayable ? 'Fornecedor' : 'Cliente / contato'}
                </label>
                <input
                  className="form-control"
                  id="party-name"
                  list="counterparty-options"
                  maxLength={160}
                  required
                  {...field('counterparty_name')}
                />
                <datalist id="counterparty-options">
                  {counterparties.map((contact) => (
                    <option key={contact.name} value={contact.name}>
                      {contact.trade_name || contact.name}
                    </option>
                  ))}
                </datalist>
                <small className="form-text">
                  <Link href="/contacts">Ver clientes e fornecedores cadastrados</Link>; se
                  necessário, também é possível informar outro nome.
                </small>
              </div>
              <div>
                <label className="form-label" htmlFor="party-type">
                  Tipo de contato
                </label>
                <select className="form-select" id="party-type" {...field('party_type')}>
                  <option value="supplier">Fornecedor</option>
                  <option value="customer">Cliente</option>
                  <option value="other">Outro contato</option>
                </select>
              </div>
            </div>
            <div className="drawer-date-grid">
              <div>
                <label className="form-label" htmlFor="document-number">
                  Documento
                </label>
                <input
                  className="form-control"
                  id="document-number"
                  maxLength={100}
                  placeholder="Número"
                  {...field('document_number')}
                />
              </div>
              <div>
                <label className="form-label" htmlFor="document-type">
                  Tipo / série
                </label>
                <div className="d-flex gap-2">
                  <input
                    className="form-control"
                    id="document-type"
                    maxLength={40}
                    placeholder="Tipo"
                    {...field('document_type')}
                  />
                  <input
                    className="form-control"
                    aria-label="Série do documento"
                    maxLength={30}
                    placeholder="Série"
                    {...field('document_series')}
                  />
                </div>
              </div>
            </div>
            <div className="drawer-date-grid">
              <div>
                <label className="form-label" htmlFor="title-category">
                  Categoria financeira
                </label>
                <select className="form-select" id="title-category" {...field('category_id')}>
                  <option value="">Sem categoria</option>
                  {categories.map((category) => (
                    <option key={category.id} value={category.id}>
                      {category.parent_name ? `${category.parent_name} / ` : ''}
                      {category.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="form-label" htmlFor="cost-center">
                  Centro de custo
                </label>
                <input className="form-control" id="cost-center" maxLength={120} {...field('cost_center')} />
              </div>
            </div>
            <div>
              <label className="form-label" htmlFor="project">
                Projeto
              </label>
              <input className="form-control" id="project" maxLength={120} {...field('project')} />
            </div>
            <div className="drawer-date-grid">
              <div>
                <label className="form-label" htmlFor="title-amount">
                  Valor original total (R$)
                </label>
                <input
                  className="form-control"
                  id="title-amount"
                  type="number"
                  min="0.01"
                  step="0.01"
                  required
                  {...field('amount')}
                />
              </div>
              <div>
                <label className="form-label" htmlFor="title-account">
                  Conta financeira
                </label>
                <select className="form-select" id="title-account" required {...field('account_id')}>
                  <option value="">Selecione</option>
                  {accounts.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="drawer-date-grid">
              <div>
                <label className="form-label" htmlFor="title-issue-date">
                  Data de emissão
                </label>
                <input
                  className="form-control"
                  id="title-issue-date"
                  type="date"
                  required
                  {...field('issue_date')}
                />
              </div>
              <div>
                <label className="form-label" htmlFor="title-due-date">
                  Data de vencimento (1ª parcela)
                </label>
                <input
                  className="form-control"
                  id="title-due-date"
                  type="date"
                  required
                  {...field('due_date')}
                />
              </div>
            </div>
            <div className="drawer-date-grid">
              <div>
                <label className="form-label" htmlFor="title-payment-method">
                  Forma de pagamento/recebimento
                </label>
                <select className="form-select" id="title-payment-method" {...field('payment_method')}>
                  {paymentMethods.map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="form-label" htmlFor="title-terms">
                  Condição
                </label>
                <select className="form-select" id="title-terms" {...field('payment_terms')}>
                  <option value="cash">À vista</option>
                  <option value="installment">Parcelado</option>
                </select>
              </div>
            </div>
            {installments && (
              <div>
                <label className="form-label" htmlFor="installment-count">
                  Número de parcelas
                </label>
                <input
                  className="form-control"
                  id="installment-count"
                  type="number"
                  min="2"
                  max="36"
                  required
                  {...field('installment_count')}
                />
                <small className="form-text">
                  O valor total será dividido em parcelas mensais; a diferença de centavos fica na
                  última.
                </small>
              </div>
            )}
            {isPayable ? (
              <>
                <div className="drawer-date-grid">
                  <div>
                    <label className="form-label" htmlFor="beneficiary">
                      Beneficiário
                    </label>
                    <input className="form-control" id="beneficiary" maxLength={160} {...field('beneficiary')} />
                  </div>
                  <div>
                    <label className="form-label" htmlFor="barcode">
                      Código de barras / linha digitável
                    </label>
                    <input className="form-control" id="barcode" maxLength={128} {...field('barcode')} />
                  </div>
                </div>
                <div>
                  <label className="form-label" htmlFor="payment-details">
                    Dados bancários ou chave Pix do favorecido
                  </label>
                  <textarea className="form-control" id="payment-details" rows={2} {...field('payment_details')} />
                </div>
                <div>
                  <label className="form-label" htmlFor="approver-reference">
                    Aprovador (se aplicável)
                  </label>
                  <input
                    className="form-control"
                    id="approver-reference"
                    maxLength={160}
                    placeholder="Nome ou referência do aprovador"
                    {...field('approver_reference')}
                  />
                </div>
              </>
            ) : (
              <>
                <div className="drawer-date-grid">
                  <div>
                    <label className="form-label" htmlFor="collection-sent-date">
                      Data de envio da cobrança
                    </label>
                    <input
                      className="form-control"
                      id="collection-sent-date"
                      type="date"
                      {...field('collection_sent_date')}
                    />
                  </div>
                  <div>
                    <label className="form-label" htmlFor="expected-receipt-date">
                      Data prevista de recebimento
                    </label>
                    <input
                      className="form-control"
                      id="expected-receipt-date"
                      type="date"
                      {...field('expected_receipt_date')}
                    />
                  </div>
                </div>
                <div className="drawer-date-grid">
                  <div>
                    <label className="form-label" htmlFor="related-reference">
                      Pedido / contrato / venda
                    </label>
                    <input
                      className="form-control"
                      id="related-reference"
                      maxLength={160}
                      {...field('related_reference')}
                    />
                  </div>
                  <div>
                    <label className="form-label" htmlFor="charge-reference">
                      Identificador ou link da cobrança
                    </label>
                    <input
                      className="form-control"
                      id="charge-reference"
                      maxLength={160}
                      {...field('charge_reference')}
                    />
                  </div>
                </div>
              </>
            )}
            <div>
              <label className="form-label" htmlFor="attachment-reference">
                Anexo (URL ou referência do arquivo)
              </label>
              <input
                className="form-control"
                id="attachment-reference"
                maxLength={512}
                placeholder="Link para nota, boleto, comprovante ou contrato"
                {...field('attachment_reference')}
              />
            </div>
            <div>
              <label className="form-label" htmlFor="title-notes">
                Observações
              </label>
              <textarea className="form-control" id="title-notes" rows={2} {...field('notes')} />
            </div>
          </div>
          <DrawerFooter
            note="Salvar título não movimenta o saldo. A baixa gera uma transação no extrato."
            onCancel={drawer.requestClose}
          >
            <button className="btn btn-primary" type="submit" disabled={form.processing}>
              Salvar título
            </button>
          </DrawerFooter>
        </form>
      </Drawer>
    </AppLayout>
  );
}
