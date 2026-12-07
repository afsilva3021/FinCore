import { useForm, usePage } from '@inertiajs/react';
import { useState } from 'react';
import ActionForm from '../components/ActionForm';
import { ErrorAlert, SuccessAlert } from '../components/Alerts';
import AppLayout, { PageHeading } from '../components/AppLayout';
import Drawer, { DrawerFooter } from '../components/Drawer';
import Pagination from '../components/Pagination';
import useDrawerForm, { SUBMIT_OPTIONS } from '../components/useDrawerForm';
import { formatDate } from '../lib/dates';
import { formatMoney, isNegative } from '../lib/money';

// Lê o arquivo OFX no navegador: UTF-8 quando válido, senão Windows-1252 (comum em bancos).
async function readOfxFile(file) {
  const buffer = await file.arrayBuffer();
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(buffer);
  } catch {
    return new TextDecoder('windows-1252').decode(buffer);
  }
}

function MatchForm({ row }) {
  const form = useForm({ financial_transaction_id: '' });
  return (
    <form
      method="post"
      action={`/reconciliation/${row.id}/match`}
      className="d-flex gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        form.post(`/reconciliation/${row.id}/match`, SUBMIT_OPTIONS);
      }}
    >
      <select
        className="form-select form-select-sm"
        name="financial_transaction_id"
        aria-label={`Movimento para conciliar com ${row.description}`}
        required
        value={form.data.financial_transaction_id}
        onChange={(event) => form.setData('financial_transaction_id', event.target.value)}
      >
        <option value="">Escolha movimento</option>
        {row.candidates.map((movement) => (
          <option key={movement.id} value={movement.id}>
            {movement.description} · {formatMoney(movement.amount)}
          </option>
        ))}
      </select>
      <button className="btn btn-sm btn-primary" type="submit" disabled={form.processing}>
        Conciliar
      </button>
    </form>
  );
}

export default function Reconciliation({ accounts, rows, pagination, message, form: filled, errors }) {
  const { auth } = usePage().props;
  const form = useForm({
    account_id: filled.account_id ?? '',
    ofx_content: filled.ofx_content ?? '',
  });
  const drawer = useDrawerForm(form, { initiallyOpen: Boolean(errors.form) && filled.ofx_content !== undefined });
  const [fileStatus, setFileStatus] = useState('');

  const loadFile = async (event) => {
    const [file] = event.target.files;
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      setFileStatus('Arquivo maior que 5 MB; divida o extrato em períodos menores.');
      return;
    }
    form.setData('ofx_content', await readOfxFile(file));
    setFileStatus(`Conteúdo de ${file.name} carregado. Revise e importe.`);
  };

  return (
    <AppLayout title="Conciliação" active="reconciliation" section="Conciliação">
      <PageHeading
        eyebrow="EXTRATOS E CONFERÊNCIA"
        title="Conciliação"
        description="Importe extratos OFX e vincule manualmente itens às movimentações liquidadas."
      >
        {auth.can_write && (
          <button
            className="btn btn-primary"
            type="button"
            aria-haspopup="dialog"
            aria-controls="ofx-import-drawer"
            aria-expanded={drawer.open}
            onClick={drawer.openDrawer}
          >
            ＋ Importar extrato
          </button>
        )}
      </PageHeading>
      <SuccessAlert message={message} />
      {!drawer.open && <ErrorAlert message={errors.form} />}
      <section className="content-card">
        <div className="card-heading">
          <div>
            <h2>Itens importados</h2>
            <p>Conciliação não altera valores nem lançamentos financeiros.</p>
          </div>
        </div>
        {rows.length ? (
          <>
            <div className="table-responsive">
              <table className="table align-middle">
                <thead>
                  <tr>
                    <th>Data</th>
                    <th>Conta</th>
                    <th>Descrição / FITID</th>
                    <th>Valor</th>
                    <th>Vínculo</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.id}>
                      <td>{formatDate(row.posted_at)}</td>
                      <td>{row.account_name}</td>
                      <td>
                        {row.description}
                        <small className="d-block text-secondary">{row.external_id}</small>
                      </td>
                      <td className={isNegative(row.amount) ? 'text-danger' : 'text-success'}>
                        {formatMoney(row.amount)}
                      </td>
                      <td>
                        {row.is_matched ? (
                          <>
                            <span className="badge text-bg-success">Conciliado</span>
                            {auth.can_write && (
                              <ActionForm
                                action={`/reconciliation/${row.id}/unmatch`}
                                className="mt-2"
                                buttonClassName="btn btn-sm btn-outline-secondary"
                              >
                                Desfazer vínculo
                              </ActionForm>
                            )}
                          </>
                        ) : auth.can_write ? (
                          <MatchForm row={row} />
                        ) : (
                          <span className="badge text-bg-light">Pendente</span>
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
          <div className="empty-state">
            <span>⟳</span>
            <h3>Nenhum extrato importado</h3>
            <p>Importe um arquivo OFX para começar.</p>
          </div>
        )}
      </section>

      <Drawer
        id="ofx-import-drawer"
        open={drawer.open}
        onRequestClose={drawer.requestClose}
        eyebrow="EXTRATOS E CONFERÊNCIA"
        title="Importar extrato OFX"
        description="Compatível com arquivos OFX 1.x em SGML; FITID evita duplicidades."
      >
        <form
          method="post"
          action="/reconciliation/import"
          className="movement-drawer-form"
          onSubmit={(event) => {
            event.preventDefault();
            form.post('/reconciliation/import', SUBMIT_OPTIONS);
          }}
        >
          <ErrorAlert message={form.errors.form} className="mx-4 mt-3 mb-0" />
          <div className="drawer-form-fields">
            <div>
              <label className="form-label" htmlFor="account_id">
                Conta financeira
              </label>
              <select
                className="form-select"
                name="account_id"
                id="account_id"
                required
                value={form.data.account_id}
                onChange={(event) => form.setData('account_id', event.target.value)}
              >
                <option value="">Selecione</option>
                {accounts.map((account) => (
                  <option key={account.id} value={account.id}>
                    {account.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="form-label" htmlFor="ofx_file">
                Arquivo OFX (opcional)
              </label>
              <input
                className="form-control"
                id="ofx_file"
                type="file"
                accept=".ofx,.OFX,application/x-ofx,text/plain"
                aria-describedby="ofx-file-status"
                onChange={loadFile}
              />
              <small className="form-text" id="ofx-file-status" aria-live="polite">
                {fileStatus || 'O arquivo é lido no navegador e o conteúdo aparece abaixo.'}
              </small>
            </div>
            <div>
              <label className="form-label" htmlFor="ofx_content">
                Conteúdo OFX
              </label>
              <textarea
                className="form-control font-monospace"
                id="ofx_content"
                name="ofx_content"
                rows={14}
                required
                placeholder="Cole o conteúdo do arquivo OFX aqui"
                value={form.data.ofx_content}
                onChange={(event) => form.setData('ofx_content', event.target.value)}
              />
            </div>
          </div>
          <DrawerFooter
            note="A importação não altera o saldo até a conciliação explícita."
            onCancel={drawer.requestClose}
          >
            <button className="btn btn-primary" type="submit" disabled={form.processing}>
              {form.processing ? 'Importando…' : 'Importar extrato'}
            </button>
          </DrawerFooter>
        </form>
      </Drawer>
    </AppLayout>
  );
}
