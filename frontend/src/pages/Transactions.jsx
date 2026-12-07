import { Link, useForm, usePage } from '@inertiajs/react';
import { useEffect, useRef, useState } from 'react';
import ActionForm from '../components/ActionForm';
import { EmptyState, ErrorAlert } from '../components/Alerts';
import AppLayout, { PageHeading } from '../components/AppLayout';
import Drawer, { DrawerFooter } from '../components/Drawer';
import Pagination from '../components/Pagination';
import useDrawerForm, { SUBMIT_OPTIONS } from '../components/useDrawerForm';
import { formatDate } from '../lib/dates';
import { MOVEMENT_TYPE_LABELS } from '../lib/labels';
import { formatMoney } from '../lib/money';

// Sugestão de categoria: aprende com os lançamentos já categorizados da organização
// (GET /api/v1/categories/suggestion). Só preenche quando a pessoa ainda não escolheu.
function useCategorySuggestion(form, categories) {
  const [hint, setHint] = useState('');
  const suggested = useRef(null);
  const request = useRef(0);
  const { description, transaction_type: type, category_id: categoryId } = form.data;

  useEffect(() => {
    const text = description.trim();
    if (type === 'transfer' || text.length < 3) return undefined;
    if (categoryId && categoryId !== suggested.current) return undefined;
    const current = ++request.current;
    const timer = window.setTimeout(async () => {
      try {
        const params = new URLSearchParams({ description: text, type });
        const response = await fetch(`/api/v1/categories/suggestion?${params}`, {
          credentials: 'same-origin',
          headers: { Accept: 'application/json' },
        });
        if (!response.ok || current !== request.current) return;
        const { suggestion } = await response.json();
        if (!suggestion || !categories.some((item) => item.id === suggestion.category_id)) {
          if (suggested.current && form.data.category_id === suggested.current) {
            form.setData('category_id', '');
          }
          suggested.current = null;
          setHint('');
          return;
        }
        suggested.current = suggestion.category_id;
        form.setData('category_id', suggestion.category_id);
        const percent = Math.round(suggestion.confidence * 100);
        setHint(
          `Sugerida pelo histórico: ${suggestion.name} (${percent}% de confiança, ${suggestion.examples} lançamento(s) parecidos). Você pode trocar.`,
        );
      } catch {
        setHint('');
      }
    }, 400);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [description, type]);

  const chooseManually = (value) => {
    if (value !== suggested.current) {
      suggested.current = null;
      setHint('');
    }
    form.setData('category_id', value);
  };

  const resetSuggestion = () => {
    suggested.current = null;
    setHint('');
  };

  return { hint, chooseManually, resetSuggestion, suggestedId: suggested.current };
}

export default function Transactions({
  operation_key: operationKey,
  today,
  accounts,
  categories,
  transactions,
  pagination,
  form: filled,
  errors,
}) {
  const { auth } = usePage().props;
  const form = useForm({
    transaction_type: filled.transaction_type ?? 'income',
    account_id: filled.account_id ?? accounts[0]?.id ?? '',
    target_account_id: filled.target_account_id ?? accounts[0]?.id ?? '',
    amount: filled.amount ?? '',
    category_id: filled.category_id ?? '',
    competence_date: filled.competence_date ?? today,
    due_date: filled.due_date ?? '',
    status: filled.status ?? 'open',
    description: filled.description ?? '',
  });
  const drawer = useDrawerForm(form, { initiallyOpen: Boolean(errors.form) && filled.description !== undefined });
  const suggestion = useCategorySuggestion(form, categories);
  const transfer = form.data.transaction_type === 'transfer';
  const typeCategories = categories.filter(
    (category) => category.transaction_type === form.data.transaction_type,
  );

  const changeType = (value) => {
    const keep = categories.some(
      (category) => category.id === form.data.category_id && category.transaction_type === value,
    );
    if (!keep || form.data.category_id === suggestion.suggestedId) suggestion.resetSuggestion();
    form.setData((data) => ({
      ...data,
      transaction_type: value,
      category_id: keep && data.category_id !== suggestion.suggestedId ? data.category_id : '',
    }));
  };

  const submit = (event) => {
    event.preventDefault();
    // A chave de idempotência vem do servidor a cada renderização: reenvios do mesmo
    // formulário não duplicam a movimentação.
    form.transform((data) => ({ ...data, operation_key: operationKey }));
    form.post('/transactions', SUBMIT_OPTIONS);
  };

  const field = (name) => ({
    name,
    value: form.data[name],
    onChange: (event) => form.setData(name, event.target.value),
  });

  return (
    <AppLayout title="Transações" active="transactions" section="Transações">
      <PageHeading
        eyebrow="GESTÃO FINANCEIRA"
        title="Transações"
        description="Receitas, despesas, transferências e liquidações."
      >
        <Link className="btn btn-outline-secondary" href="/accounts">
          Gerenciar contas
        </Link>
        {auth.can_write && (
          <button
            className="btn btn-primary"
            type="button"
            aria-haspopup="dialog"
            aria-controls="movement-drawer"
            aria-expanded={drawer.open}
            onClick={drawer.openDrawer}
          >
            + Nova Movimentação
          </button>
        )}
      </PageHeading>
      {!drawer.open && <ErrorAlert message={errors.form} />}
      <article className="panel-card transactions-table-card">
        <div className="panel-heading">
          <div>
            <h3>Extrato interno</h3>
            <p>Mais recentes primeiro, 50 por página. Saldos consideram somente itens liquidados.</p>
          </div>
          <span className="step-count">{transactions.length} item(ns)</span>
        </div>
        {transactions.length ? (
          <>
            <div className="table-responsive mt-3">
              <table className="table align-middle">
                <thead>
                  <tr>
                    <th>Descrição</th>
                    <th>Conta</th>
                    <th>Competência</th>
                    <th>Status</th>
                    <th className="text-end">Valor</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {transactions.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <strong>{item.description}</strong>
                        <small className="d-block text-secondary">
                          {item.category_name ||
                            MOVEMENT_TYPE_LABELS[item.transaction_type] ||
                            item.transaction_type}
                        </small>
                      </td>
                      <td>{item.account_name}</td>
                      <td>{formatDate(item.competence_date)}</td>
                      <td>
                        <span
                          className={`type-pill ${item.status === 'settled' ? 'status-settled' : 'status-open'}`}
                        >
                          {item.status === 'settled' ? 'Liquidada' : 'Em aberto'}
                        </span>
                      </td>
                      <td
                        className={`text-end fw-semibold ${item.is_inflow ? 'amount-income' : 'amount-expense'}`}
                      >
                        {formatMoney(item.amount, { signed: true, inflow: item.is_inflow })}
                      </td>
                      <td>
                        {auth.can_write && item.can_settle && (
                          <ActionForm
                            action={`/transactions/${item.id}/settle`}
                            buttonClassName="btn btn-sm btn-outline-success"
                          >
                            Liquidar
                          </ActionForm>
                        )}
                        {auth.can_write && item.can_reverse && (
                          <ActionForm
                            action={`/transactions/${item.id}/reverse`}
                            data={{ operation_key: item.reversal_key }}
                            confirm={{
                              title: 'Confirmar estorno',
                              message: 'Criar um lançamento compensatório para esta operação?',
                              confirmText: 'Confirmar estorno',
                            }}
                            buttonClassName="btn btn-sm btn-outline-danger"
                          >
                            Estornar
                          </ActionForm>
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
          <EmptyState icon="⇄" title="Nenhuma movimentação ainda">
            Registre uma receita, despesa ou transferência para começar.
          </EmptyState>
        )}
      </article>

      <Drawer
        id="movement-drawer"
        open={drawer.open}
        onRequestClose={drawer.requestClose}
        eyebrow="NOVA MOVIMENTAÇÃO"
        title="Registrar lançamento"
        description="Preencha os dados da operação financeira."
      >
        {!accounts.length ? (
          <div className="alert alert-info m-4">
            Cadastre uma conta financeira antes de registrar movimentações.{' '}
            <Link href="/accounts">Criar conta</Link>
          </div>
        ) : (
          <form method="post" action="/transactions" className="movement-drawer-form" onSubmit={submit}>
            <ErrorAlert message={form.errors.form} className="mx-4 mt-3 mb-0" />
            <div className="drawer-form-fields">
              <div>
                <label className="form-label" htmlFor="movement-type">
                  Tipo
                </label>
                <select
                  className="form-select"
                  id="movement-type"
                  name="transaction_type"
                  value={form.data.transaction_type}
                  onChange={(event) => changeType(event.target.value)}
                >
                  <option value="income">Receita</option>
                  <option value="expense">Despesa</option>
                  <option value="transfer">Transferência</option>
                </select>
              </div>
              <div>
                <label className="form-label" htmlFor="movement-account">
                  Conta
                </label>
                <select className="form-select" id="movement-account" required {...field('account_id')}>
                  {accounts.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.name}
                    </option>
                  ))}
                </select>
              </div>
              {transfer && (
                <div>
                  <label className="form-label" htmlFor="target-account">
                    Conta de destino
                  </label>
                  <select className="form-select" id="target-account" {...field('target_account_id')}>
                    {accounts.map((account) => (
                      <option key={account.id} value={account.id}>
                        {account.name}
                      </option>
                    ))}
                  </select>
                </div>
              )}
              <div>
                <label className="form-label" htmlFor="movement-amount">
                  Valor (R$)
                </label>
                <input
                  className="form-control"
                  id="movement-amount"
                  type="number"
                  min="0.01"
                  step="0.01"
                  required
                  placeholder="0,00"
                  {...field('amount')}
                />
              </div>
              {!transfer && (
                <div>
                  <label className="form-label" htmlFor="movement-category">
                    Categoria
                  </label>
                  <select
                    className="form-select"
                    id="movement-category"
                    name="category_id"
                    value={form.data.category_id}
                    onChange={(event) => suggestion.chooseManually(event.target.value)}
                  >
                    <option value="">Sem categoria</option>
                    {typeCategories.map((category) => (
                      <option key={category.id} value={category.id}>
                        {category.parent_name ? `${category.parent_name} / ` : ''}
                        {category.name}
                      </option>
                    ))}
                  </select>
                  {suggestion.hint && (
                    <div className="form-text category-hint" aria-live="polite">
                      {suggestion.hint}
                    </div>
                  )}
                </div>
              )}
              <div className="drawer-date-grid">
                <div>
                  <label className="form-label" htmlFor="movement-date">
                    Data de competência
                  </label>
                  <input
                    className="form-control"
                    id="movement-date"
                    type="date"
                    required
                    {...field('competence_date')}
                  />
                </div>
                {!transfer && (
                  <div>
                    <label className="form-label" htmlFor="due-date">
                      Vencimento
                    </label>
                    <input className="form-control" id="due-date" type="date" {...field('due_date')} />
                  </div>
                )}
              </div>
              {!transfer && (
                <div>
                  <label className="form-label" htmlFor="movement-status">
                    Situação
                  </label>
                  <select className="form-select" id="movement-status" {...field('status')}>
                    <option value="open">Em aberto</option>
                    <option value="settled">Liquidada</option>
                  </select>
                </div>
              )}
              <div>
                <label className="form-label" htmlFor="movement-description">
                  Descrição
                </label>
                <input
                  className="form-control"
                  id="movement-description"
                  maxLength={240}
                  required
                  placeholder="Ex.: Serviço prestado"
                  {...field('description')}
                />
              </div>
            </div>
            <DrawerFooter
              note="Valores em BRL. Transferências geram movimentos nas duas contas."
              onCancel={drawer.requestClose}
            >
              <button className="btn btn-primary" type="submit" disabled={form.processing}>
                Salvar movimentação
              </button>
            </DrawerFooter>
          </form>
        )}
      </Drawer>
    </AppLayout>
  );
}
