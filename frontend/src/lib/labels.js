export const ACCOUNT_TYPE_LABELS = { bank: 'Conta bancária', cash: 'Caixa', wallet: 'Carteira' };

export const MOVEMENT_TYPE_LABELS = {
  income: 'Receita',
  expense: 'Despesa',
  transfer_in: 'Transferência recebida',
  transfer_out: 'Transferência enviada',
};

export const MOVEMENT_STATUS_LABELS = { open: 'Em aberto', settled: 'Liquidada' };

export const TITLE_STATE_LABELS = {
  overdue: 'Vencido',
  open: 'Em aberto',
  partial: 'Parcial',
  settled: 'Pago/recebido',
  cancelled: 'Cancelado',
};

export const TITLE_FILTER_LABELS = {
  all: 'Todos os títulos',
  settled: 'Liquidados',
  partial: 'Parciais',
  cancelled: 'Cancelados',
  overdue: 'Em atraso',
  open: 'Em aberto',
};

export const PARTY_TYPE_LABELS = { supplier: 'Fornecedor', customer: 'Cliente', other: 'Contato' };

export const LEDGER_TYPE_LABELS = {
  asset: 'Ativo',
  liability: 'Passivo',
  equity: 'Patrimônio líquido',
  revenue: 'Receita',
  expense: 'Despesa',
};

export function titleStatusClass(state, status) {
  if (state === 'overdue') return 'title-status-late';
  if (status === 'settled') return 'status-settled';
  if (status === 'open' || status === 'partial') return 'status-open';
  return 'status-cancelled';
}
