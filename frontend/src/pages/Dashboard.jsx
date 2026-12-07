import { Link, usePage } from '@inertiajs/react';
import AppLayout from '../components/AppLayout';
import { formatDate } from '../lib/dates';
import { ACCOUNT_TYPE_LABELS } from '../lib/labels';
import { formatMoney } from '../lib/money';

function Metric({ label, icon, tone, value, hint }) {
  return (
    <article className="metric-card">
      <div className="metric-top">
        <span>{label}</span>
        <span className={`metric-icon ${tone}`}>{icon}</span>
      </div>
      <strong className="metric-value">{value}</strong>
      <small>{hint}</small>
    </article>
  );
}

export default function Dashboard({ total_balance, income, expenses, open_count, balances, recent }) {
  const organization = usePage().props.auth?.organization?.name ?? '';
  return (
    <AppLayout title="Visão geral" active="dashboard" section="Visão geral">
      <div className="page-heading">
        <div>
          <span className="eyebrow">RESUMO FINANCEIRO</span>
          <h1>Visão geral</h1>
          <p>Posição financeira atual de {organization}.</p>
        </div>
        <Link className="btn btn-primary" href="/transactions">
          + Nova movimentação
        </Link>
      </div>
      <div className="dashboard-context">
        <span className="context-mark">{organization.slice(0, 1).toUpperCase()}</span>
        <div>
          <strong>{organization}</strong>
          <small>Indicadores calculados a partir das contas e transações cadastradas.</small>
        </div>
        <Link href="/accounts">
          Ver contas <span>→</span>
        </Link>
      </div>

      <div className="section-heading">
        <div>
          <h2>Indicadores realizados</h2>
          <p>Valores de movimentações liquidadas e saldos atuais.</p>
        </div>
      </div>
      <section className="metrics-grid" aria-label="Indicadores financeiros">
        <Metric
          label="Saldo realizado"
          icon="↗"
          tone="mint"
          value={formatMoney(total_balance)}
          hint="Soma atual dos saldos das contas"
        />
        <Metric
          label="Receitas liquidadas"
          icon="＋"
          tone="blue"
          value={formatMoney(income)}
          hint="Total recebido nas movimentações cadastradas"
        />
        <Metric
          label="Despesas liquidadas"
          icon="−"
          tone="coral"
          value={formatMoney(expenses)}
          hint="Total pago nas movimentações cadastradas"
        />
        <Metric
          label="Em aberto"
          icon="◷"
          tone="violet"
          value={open_count}
          hint="Movimentações ainda não liquidadas"
        />
      </section>

      <section className="dashboard-lower real-data-panels">
        <article className="panel-card chart-panel">
          <div className="panel-heading">
            <div>
              <h3>Movimentações recentes</h3>
              <p>Registros mais recentes do banco de dados</p>
            </div>
            <Link className="panel-action" href="/transactions">
              Ver extrato →
            </Link>
          </div>
          {recent.length ? (
            <div className="recent-list">
              {recent.map((item) => (
                <div className="recent-row" key={item.id}>
                  <span className={`recent-icon ${item.is_inflow ? 'mint' : 'coral'}`}>
                    {item.is_inflow ? '＋' : '−'}
                  </span>
                  <span className="recent-copy">
                    <strong>{item.description}</strong>
                    <small>
                      {item.account_name} · {formatDate(item.competence_date)}
                    </small>
                  </span>
                  <span className="recent-amount">
                    {formatMoney(item.amount, { signed: true, inflow: item.is_inflow })}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div className="empty-chart">
              <div className="empty-chart-icon">⌁</div>
              <strong>Nenhuma movimentação cadastrada</strong>
              <span>
                Quando você registrar receitas, despesas ou transferências, elas aparecerão aqui.
              </span>
            </div>
          )}
        </article>
        <article className="panel-card account-balance-panel">
          <div className="panel-heading">
            <div>
              <h3>Saldos por conta</h3>
              <p>Saldo inicial mais movimentos liquidados</p>
            </div>
            <Link className="panel-action" href="/accounts">
              Gerenciar →
            </Link>
          </div>
          {balances.length ? (
            <div className="recent-list">
              {balances.map((account) => (
                <div className="recent-row" key={account.id}>
                  <span className="account-balance-icon">▤</span>
                  <span className="recent-copy">
                    <strong>{account.name}</strong>
                    <small>
                      {account.bank_name ||
                        ACCOUNT_TYPE_LABELS[account.account_type] ||
                        account.account_type}{' '}
                      · {account.currency}
                    </small>
                  </span>
                  <span className="recent-amount">{formatMoney(account.balance)}</span>
                </div>
              ))}
            </div>
          ) : (
            <div className="empty-chart">
              <div className="empty-chart-icon">▤</div>
              <strong>Nenhuma conta cadastrada</strong>
              <span>Cadastre um banco e uma conta para acompanhar os saldos reais.</span>
              <Link className="panel-action" href="/accounts">
                Cadastrar conta →
              </Link>
            </div>
          )}
        </article>
      </section>
    </AppLayout>
  );
}
