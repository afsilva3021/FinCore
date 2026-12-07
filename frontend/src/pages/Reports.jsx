import { router } from '@inertiajs/react';
import { useState } from 'react';
import { ErrorAlert } from '../components/Alerts';
import AppLayout from '../components/AppLayout';
import { formatDate } from '../lib/dates';
import { MOVEMENT_STATUS_LABELS, MOVEMENT_TYPE_LABELS } from '../lib/labels';
import { formatMoney } from '../lib/money';

export default function Reports({ start, end, movements, income, expenses, result, errors }) {
  const [period, setPeriod] = useState({ start, end });
  const query = new URLSearchParams({ start, end }).toString();

  const submit = (event) => {
    event.preventDefault();
    router.get('/reports', period, { preserveScroll: true });
  };

  return (
    <AppLayout title="Relatórios" active="reports" section="Relatórios">
      <div className="page-heading">
        <div>
          <span className="eyebrow">ANÁLISE FINANCEIRA</span>
          <h1>Relatórios</h1>
          <p>Consulte movimentações por competência e exporte dados do período.</p>
        </div>
      </div>
      <ErrorAlert message={errors.form} />
      <section className="content-card mb-4">
        <form className="row g-3 align-items-end" method="get" action="/reports" onSubmit={submit}>
          <div className="col-sm-4">
            <label className="form-label" htmlFor="start">
              De
            </label>
            <input
              className="form-control"
              type="date"
              id="start"
              name="start"
              required
              value={period.start}
              onChange={(event) => setPeriod({ ...period, start: event.target.value })}
            />
          </div>
          <div className="col-sm-4">
            <label className="form-label" htmlFor="end">
              Até
            </label>
            <input
              className="form-control"
              type="date"
              id="end"
              name="end"
              required
              value={period.end}
              onChange={(event) => setPeriod({ ...period, end: event.target.value })}
            />
          </div>
          <div className="col-sm-4 d-flex gap-2">
            <button className="btn btn-primary" type="submit">
              Aplicar
            </button>
            {/* Downloads são links comuns: o arquivo não passa pelo Inertia. */}
            <a className="btn btn-outline-secondary" href={`/reports.csv?${query}`}>
              CSV
            </a>
            <a className="btn btn-outline-secondary" href={`/reports.pdf?${query}`}>
              PDF
            </a>
          </div>
        </form>
      </section>
      <div className="stats-grid mb-4">
        <article className="stat-card">
          <span>Receitas realizadas</span>
          <strong>{formatMoney(income)}</strong>
        </article>
        <article className="stat-card">
          <span>Despesas realizadas</span>
          <strong>{formatMoney(expenses)}</strong>
        </article>
        <article className="stat-card">
          <span>Resultado realizado</span>
          <strong>{formatMoney(result)}</strong>
        </article>
      </div>
      <section className="content-card">
        <div className="card-heading">
          <div>
            <h2>Movimentações</h2>
            <p>O saldo do período considera apenas receitas e despesas liquidadas.</p>
          </div>
        </div>
        <div className="table-responsive">
          <table className="table align-middle">
            <thead>
              <tr>
                <th>Competência</th>
                <th>Descrição</th>
                <th>Conta</th>
                <th>Categoria</th>
                <th>Tipo</th>
                <th>Estado</th>
                <th className="text-end">Valor</th>
              </tr>
            </thead>
            <tbody>
              {movements.length ? (
                movements.map((item) => (
                  <tr key={item.id}>
                    <td>{formatDate(item.competence_date)}</td>
                    <td>{item.description}</td>
                    <td>{item.account_name}</td>
                    <td>{item.category_name || '—'}</td>
                    <td>{MOVEMENT_TYPE_LABELS[item.transaction_type] ?? item.transaction_type}</td>
                    <td>{MOVEMENT_STATUS_LABELS[item.status] ?? item.status}</td>
                    <td className="text-end">
                      {formatMoney(item.amount, { signed: true, inflow: item.is_inflow })}
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={7} className="text-center text-secondary py-4">
                    Nenhuma movimentação no período.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </AppLayout>
  );
}
