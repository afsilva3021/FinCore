// Teste de fumaça: cada página React renderiza com props no formato enviado pelo Robyn
// (src/fincore/presentation/web.py e props.py), sem erros de execução.
import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { createServer } from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
let server;
let renderPage;

before(async () => {
  server = await createServer({
    root,
    logLevel: 'error',
    server: { middlewareMode: true, hmr: false },
    appType: 'custom',
  });
  ({ renderPage } = await server.ssrLoadModule('/tests/render-entry.jsx'));
});

after(async () => {
  await server?.close();
});

const ownerAuth = {
  user: { name: 'Ana Souza', email: 'ana@example.test' },
  organization: { name: 'Org Exemplo' },
  role: 'owner',
  role_label: 'Proprietário',
  can_write: true,
  can_manage_members: true,
};
const viewerAuth = { ...ownerAuth, role: 'viewer', role_label: 'Somente leitura', can_write: false, can_manage_members: false };
const shared = { auth: ownerAuth, csrf: 'token', errors: {} };
const pagination = { number: 2, previous_url: '?page=1', next_url: '?page=3' };
const account = { id: 'acc-1', name: 'Conta principal' };
const accountRow = {
  id: 'acc-1',
  name: 'Conta principal',
  bank_name: 'Banco Teste',
  bank_code: '001',
  branch_number: '0123-4',
  account_number: '12345-6',
  account_type: 'bank',
  currency: 'BRL',
  is_active: true,
  balance: '1500.00',
};
const movement = {
  id: 'mov-1',
  description: 'Venda de serviço',
  transaction_type: 'income',
  account_name: 'Conta principal',
  competence_date: '2026-12-01',
  status: 'settled',
  amount: '250.00',
  is_inflow: true,
  category_name: 'Vendas',
};
const category = { id: 'cat-1', name: 'Vendas', parent_name: 'Receitas', transaction_type: 'income' };

const scenarios = [
  ['Auth/Login', { auth: null, csrf: 'abc', errors: { form: 'E-mail ou senha inválidos.' } }, ['Acesse sua conta', 'E-mail ou senha inválidos.']],
  ['Auth/Register', { auth: null, csrf: 'abc', errors: {}, form: { email: 'a@b.test' }, password_rules: 'Use 12 caracteres.' }, ['Crie sua conta', 'Use 12 caracteres.', 'a@b.test']],
  ['Forbidden', { ...shared, message: 'Só proprietários gerenciam membros.' }, ['Ação não permitida']],
  ['Dashboard', { ...shared, total_balance: '1500.00', income: '250.00', expenses: '0.00', open_count: 2, balances: [accountRow], recent: [movement] }, ['R$ 1.500,00', 'Venda de serviço', 'href="/customers"', 'Membros']],
  ['Dashboard', { ...shared, auth: viewerAuth, total_balance: '0.00', income: '0.00', expenses: '0.00', open_count: 0, balances: [], recent: [] }, ['Perfil somente leitura', 'Nenhuma conta cadastrada']],
  ['Accounts', { ...shared, accounts: [accountRow], editing_account: null, form: {} }, ['Contas cadastradas', 'Banco 001', 'Desativar']],
  ['Accounts', { ...shared, accounts: [accountRow], editing_account: { ...accountRow, balance: undefined }, form: {}, errors: { form: 'Já existe uma conta com esse nome.' } }, ['Editar conta', 'Já existe uma conta com esse nome.']],
  ['Categories', { ...shared, categories: [{ id: 'g', name: 'Receitas', parent_id: null, parent_name: '', category_kind: 'synthetic', transaction_type: 'income' }, { id: 'cat-1', name: 'Vendas', parent_id: 'g', parent_name: 'Receitas', category_kind: 'analytic', transaction_type: 'income' }], parent_categories: [{ id: 'g', name: 'Receitas', transaction_type: 'income' }], form: {} }, ['Suas categorias', 'Nova subcategoria']],
  ['Transactions', { ...shared, operation_key: 'k', today: '2026-12-06', accounts: [account], categories: [category], transactions: [{ ...movement, can_settle: false, can_reverse: true, reversal_key: 'r' }, { ...movement, id: 'mov-2', status: 'open', can_settle: true, can_reverse: false, reversal_key: 'r2' }], pagination, form: { transaction_type: 'income' } }, ['Extrato interno', '+ R$ 250,00', 'Estornar', 'Liquidar', 'Página 2']],
  ['Titles', { ...shared, title_type: 'payable', accounts: [account], categories: [category], counterparties: [{ name: 'Fornecedor A', trade_name: '' }], payment_methods: [['pix', 'Pix'], ['other', 'Outro']], titles: [{ id: 't-1', reference: 'NF 1 123', description: 'Aluguel', installment_number: 1, installment_count: 3, counterparty_name: 'Fornecedor A', party_type: 'supplier', related_reference: '', category_name: 'Vendas', account_id: 'acc-1', account_name: 'Conta principal', issue_date: '2026-11-01', due_date: '2026-11-10', original_amount: '300.00', balance: '100.00', status: 'partial', state: 'overdue', payment_method: 'pix', can_settle: true, can_cancel: false, operation_key: 'op' }], pagination, summary: { title_count: 1, open_count: 1, open_total: '100.00', overdue_count: 1, overdue_total: '100.00' }, filters: { q: '', status: 'open', due_from: '', due_to: '' }, today: '2026-12-06', form: {} }, ['Contas a pagar', 'Vencido', 'Parcela 1/3', 'Pagar', 'Beneficiário']],
  ['Titles', { ...shared, title_type: 'receivable', accounts: [], categories: [], counterparties: [], payment_methods: [['pix', 'Pix']], titles: [], pagination: { number: 1, previous_url: null, next_url: null }, summary: { title_count: 0, open_count: 0, open_total: '0.00', overdue_count: 0, overdue_total: '0.00' }, filters: { q: 'x', status: 'all', due_from: '', due_to: '' }, today: '2026-12-06', form: {} }, ['Contas a receber', 'Ajuste os filtros', 'Pedido / contrato / venda']],
  ['Contacts', { ...shared, contacts: [{ id: 'c-1', name: 'Empresa de teste', trade_name: 'Empresa Teste', person_type: 'company', tax_id: '12.345.678/0001-90', email: '', phone: '', is_customer: true, is_supplier: true, is_active: false }], pagination, role: 'supplier', status: 'all', form: { person_type: 'individual', is_supplier: 'true' }, editing: false, message: 'Contato cadastrado.' }, ['Fornecedores', 'Cliente · Fornecedor', 'Reativar', 'Contato cadastrado.']],
  ['Accounting', { ...shared, idempotency_key: 'k', today: '2026-12-06', accounts: [{ id: 'a1', code: '1', name: 'Ativo', account_type: 'asset', is_synthetic: true, parent_id: null, balance: '10.00' }, { id: 'a2', code: '1.1', name: 'Caixa', account_type: 'asset', is_synthetic: false, parent_id: 'a1', balance: '10.00' }, { id: 'a3', code: '3.1', name: 'Capital', account_type: 'equity', is_synthetic: false, parent_id: null, balance: '10.00' }], entries: [{ id: 'e1', entry_date: '2026-12-01', description: 'Aporte', status: 'draft', is_reversal: false, is_reversed: false, debit_total: '10.00', credit_total: '10.00', lines: [{ account_id: 'a2', account_code: '1.1', account_name: 'Caixa', debit: '10.00', credit: '0.00' }, { account_id: 'a3', account_code: '3.1', account_name: 'Capital', debit: '0.00', credit: '10.00' }] }, { id: 'e2', entry_date: '2026-12-02', description: 'Efetivado', status: 'posted', is_reversal: false, is_reversed: false, debit_total: '1.00', credit_total: '1.00', lines: [] }], pagination, open_drawer: 'entry' }, ['Plano de contas', 'Editar linhas do rascunho', 'Estornar', 'Saldo normal']],
  ['Reconciliation', { ...shared, accounts: [account], rows: [{ id: 's1', posted_at: '2026-12-01', account_name: 'Conta principal', description: 'PIX', external_id: 'FIT1', amount: '-50.00', is_matched: false, candidates: [{ id: 'mov-1', description: 'Venda', amount: '50.00' }] }, { id: 's2', posted_at: '2026-12-01', account_name: 'Conta principal', description: 'TED', external_id: 'FIT2', amount: '20.00', is_matched: true, candidates: [] }], pagination, message: '1 lançamento(s) importado(s).', form: {} }, ['Itens importados', '−R$ 50,00', 'Desfazer vínculo', 'Conciliar']],
  ['Reports', { ...shared, start: '2026-12-01', end: '2026-12-06', movements: [movement], income: '250.00', expenses: '100.00', result: '150.00' }, ['Relatórios', 'reports.csv?start=2026-12-01', 'R$ 150,00', 'Liquidada']],
  ['Integrations', { ...shared, result: { adapter: 'pix', status: 'simulated', message: 'Pix simulado criado.', reference: 'SIM-1', amount: '10.00' } }, ['Simulação local', 'Pix simulado criado.', 'R$ 10,00']],
  ['Members', { ...shared, members: [{ id: 'm1', name: 'Ana Souza', email: 'ana@example.test', role: 'owner', is_active: true, is_me: true }, { id: 'm2', name: 'Leitor', email: 'l@example.test', role: 'viewer', is_active: false, is_me: false }], roles: [['owner', 'Proprietário'], ['viewer', 'Somente leitura']], role_descriptions: { owner: 'Tudo.', viewer: 'Consulta.' }, password_rules: 'Regras.', message: null, form: {} }, ['Membros e perfis', 'você', 'Reativar']],
];

for (const [component, props, expected] of scenarios) {
  test(`${component} renderiza (${expected[0]})`, async () => {
    const { body } = await renderPage({ component, props, url: '/', version: 'teste' });
    // O React separa textos adjacentes com <!-- --> no HTML do servidor.
    const html = body.replaceAll('<!-- -->', '');
    for (const text of expected) {
      assert.ok(html.includes(text), `"${text}" não apareceu em ${component}`);
    }
  });
}

test('login sem cadastro público não mostra o link de criar conta', async () => {
  const { body } = await renderPage({
    component: 'Auth/Login',
    props: { auth: null, csrf: 'abc', errors: {}, registration_open: false },
    url: '/login',
    version: 'teste',
  });
  assert.ok(!body.includes('href="/register"'));
  assert.ok(body.includes('Peça a um proprietário'));
});

test('perfil somente leitura não recebe botões de escrita', async () => {
  const { body } = await renderPage({
    component: 'Accounts',
    props: { ...shared, auth: viewerAuth, accounts: [accountRow], editing_account: null, form: {} },
    url: '/accounts',
    version: 'teste',
  });
  assert.ok(!body.includes('Nova conta bancária'));
  assert.ok(!body.includes('Desativar'));
});
