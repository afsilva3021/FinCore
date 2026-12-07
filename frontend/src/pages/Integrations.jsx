import { useForm, usePage } from '@inertiajs/react';
import { ErrorAlert } from '../components/Alerts';
import AppLayout from '../components/AppLayout';
import { SUBMIT_OPTIONS } from '../components/useDrawerForm';
import { formatMoney } from '../lib/money';

export default function Integrations({ result, errors }) {
  const { auth } = usePage().props;
  const form = useForm({ adapter: 'pix', amount: '' });
  const needsAmount = form.data.adapter !== 'open_finance';

  const submit = (event) => {
    event.preventDefault();
    form.transform((data) => ({ adapter: data.adapter, amount: needsAmount ? data.amount : '' }));
    form.post('/integrations/simulate', SUBMIT_OPTIONS);
  };

  return (
    <AppLayout title="Integrações" active="integrations" section="Integrações simuladas">
      <div className="page-heading">
        <div>
          <span className="eyebrow">AMBIENTE LOCAL DE DEMONSTRAÇÃO</span>
          <h1>Integrações</h1>
          <p>Experimente os contratos internos sem chamar serviços externos.</p>
        </div>
      </div>
      <div className="alert alert-warning" role="status">
        <strong>Simulação local:</strong> não são enviados pagamentos, webhooks, consentimentos ou
        dados bancários.
      </div>
      <ErrorAlert message={errors.form} />
      {result && (
        <section className="content-card mb-4">
          <span className="badge text-bg-info">SIMULADO</span>
          <h2 className="mt-2">{result.message}</h2>
          <p>
            Referência: <code>{result.reference}</code>
          </p>
          {result.amount && <p>Valor de demonstração: {formatMoney(result.amount)}</p>}
        </section>
      )}
      <section className="content-card">
        <div className="card-heading">
          <div>
            <h2>Executar cenário demonstrativo</h2>
            <p>Os identificadores são fictícios e não são persistidos.</p>
          </div>
        </div>
        {auth.can_write ? (
          <form method="post" action="/integrations/simulate" className="row g-3" onSubmit={submit}>
            <div className="col-md-6">
              <label className="form-label" htmlFor="adapter">
                Contrato
              </label>
              <select
                className="form-select"
                id="adapter"
                name="adapter"
                required
                value={form.data.adapter}
                onChange={(event) => form.setData('adapter', event.target.value)}
              >
                <option value="pix">Pix — criação simulada</option>
                <option value="boleto">Boleto — emissão simulada</option>
                <option value="card">Cartão — autorização simulada</option>
                <option value="webhook">Webhook — evento fictício</option>
                <option value="open_finance">Open Finance — consentimento fictício</option>
              </select>
            </div>
            {needsAmount && (
              <div className="col-md-4">
                <label className="form-label" htmlFor="amount">
                  Valor de demonstração
                </label>
                <div className="input-group">
                  <span className="input-group-text">R$</span>
                  <input
                    className="form-control"
                    id="amount"
                    name="amount"
                    inputMode="decimal"
                    placeholder="0,00"
                    required
                    value={form.data.amount}
                    onChange={(event) => form.setData('amount', event.target.value)}
                  />
                </div>
              </div>
            )}
            <div className="col-12">
              <button className="btn btn-primary" type="submit" disabled={form.processing}>
                Simular
              </button>
            </div>
          </form>
        ) : (
          <p className="mb-0 text-secondary">Perfil somente leitura: a simulação não está disponível.</p>
        )}
      </section>
      <section className="content-card mt-4">
        <h2>Limites atuais</h2>
        <ul className="mb-0">
          <li>Sem conexão com bancos, bandeiras ou provedores.</li>
          <li>Sem envio de pagamentos reais ou cobrança.</li>
          <li>Sem consentimento Open Finance ou persistência de tokens.</li>
          <li>Webhook é apenas um exemplo de evento interno, sem endpoint público.</li>
        </ul>
      </section>
    </AppLayout>
  );
}
