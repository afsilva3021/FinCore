import { useForm, usePage } from '@inertiajs/react';
import { EmptyState, ErrorAlert } from '../components/Alerts';
import AppLayout, { PageHeading } from '../components/AppLayout';
import Drawer, { DrawerFooter } from '../components/Drawer';
import useDrawerForm, { SUBMIT_OPTIONS } from '../components/useDrawerForm';

export default function Categories({ categories, parent_categories: parents, form: filled, errors }) {
  const { auth } = usePage().props;
  const form = useForm({
    name: filled.name ?? '',
    transaction_type: filled.transaction_type ?? 'expense',
    category_kind: filled.category_kind ?? 'analytic',
    parent_id: filled.parent_id ?? '',
  });
  const drawer = useDrawerForm(form, { initiallyOpen: Boolean(errors.form) });
  const synthetic = form.data.category_kind === 'synthetic';
  const availableParents = synthetic
    ? []
    : parents.filter((parent) => parent.transaction_type === form.data.transaction_type);

  const changeType = (transactionType) => {
    form.setData((data) => ({
      ...data,
      transaction_type: transactionType,
      parent_id: parents.some(
        (parent) => parent.id === data.parent_id && parent.transaction_type === transactionType,
      )
        ? data.parent_id
        : '',
    }));
  };

  const changeKind = (kind) => {
    form.setData((data) => ({
      ...data,
      category_kind: kind,
      parent_id: kind === 'synthetic' ? '' : data.parent_id,
    }));
  };

  const newSubcategory = (category) => {
    form.setData((data) => ({
      ...data,
      transaction_type: category.transaction_type,
      category_kind: 'analytic',
      parent_id: category.id,
    }));
    drawer.openDrawer();
  };

  const submit = (event) => {
    event.preventDefault();
    form.post('/categories', SUBMIT_OPTIONS);
  };

  return (
    <AppLayout title="Categorias" active="categories" section="Categorias">
      <PageHeading
        eyebrow="GESTÃO FINANCEIRA"
        title="Categorias"
        description="Classifique receitas e despesas para organizar seus relatórios."
      >
        {auth.can_write && (
          <button
            className="btn btn-primary"
            type="button"
            aria-haspopup="dialog"
            aria-controls="category-drawer"
            aria-expanded={drawer.open}
            onClick={drawer.openDrawer}
          >
            ＋ Nova categoria
          </button>
        )}
      </PageHeading>
      {!drawer.open && <ErrorAlert message={errors.form} />}
      <article className="panel-card transactions-table-card">
        <div className="panel-heading">
          <div>
            <h3>Suas categorias</h3>
            <p>Grupos sintéticos organizam as categorias; apenas analíticas recebem movimentos.</p>
          </div>
          <span className="step-count">{categories.length} categoria(s)</span>
        </div>
        {categories.length ? (
          <div className="table-responsive mt-3">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>Categoria</th>
                  <th>Grupo</th>
                  <th>Tipo</th>
                </tr>
              </thead>
              <tbody>
                {categories.map((category) => (
                  <tr key={category.id}>
                    <td>
                      {category.parent_id && <span className="text-secondary me-1">↳</span>}
                      <strong>{category.name}</strong>
                      {category.parent_name && (
                        <small className="d-block text-secondary">{category.parent_name}</small>
                      )}
                      {category.category_kind === 'synthetic' && auth.can_write && (
                        <button
                          className="btn btn-sm btn-outline-primary ms-2"
                          type="button"
                          onClick={() => newSubcategory(category)}
                        >
                          ＋ Nova subcategoria
                        </button>
                      )}
                    </td>
                    <td>
                      <span
                        className={`type-pill ${category.category_kind === 'synthetic' ? 'account-kind-synthetic' : 'account-kind-analytic'}`}
                      >
                        {category.category_kind === 'synthetic' ? 'Sintética' : 'Analítica'}
                      </span>
                    </td>
                    <td>
                      <span
                        className={`type-pill ${category.transaction_type === 'income' ? 'type-income' : 'type-expense'}`}
                      >
                        {category.transaction_type === 'income' ? 'Receita' : 'Despesa'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState icon="◈" title="Nenhuma categoria cadastrada">
            Crie grupos sintéticos e categorias analíticas para classificar as movimentações.
          </EmptyState>
        )}
      </article>

      <Drawer
        id="category-drawer"
        open={drawer.open}
        onRequestClose={drawer.requestClose}
        eyebrow="CATEGORIAS"
        title="Cadastrar categoria"
        description="Escolha o tipo e a posição na hierarquia."
      >
        <form method="post" action="/categories" className="movement-drawer-form" onSubmit={submit}>
          <ErrorAlert message={form.errors.form} className="mx-4 mt-3 mb-0" />
          <div className="drawer-form-fields">
            <div>
              <label className="form-label" htmlFor="category-name">
                Nome
              </label>
              <input
                className="form-control"
                id="category-name"
                name="name"
                maxLength={100}
                placeholder="Ex.: Vendas"
                required
                value={form.data.name}
                onChange={(event) => form.setData('name', event.target.value)}
              />
            </div>
            <div>
              <label className="form-label" htmlFor="category-type">
                Tipo
              </label>
              <select
                className="form-select"
                id="category-type"
                name="transaction_type"
                value={form.data.transaction_type}
                onChange={(event) => changeType(event.target.value)}
              >
                <option value="income">Receita</option>
                <option value="expense">Despesa</option>
              </select>
            </div>
            <div>
              <label className="form-label" htmlFor="category-kind">
                Classificação
              </label>
              <select
                className="form-select"
                id="category-kind"
                name="category_kind"
                value={form.data.category_kind}
                onChange={(event) => changeKind(event.target.value)}
              >
                <option value="analytic">Analítica — recebe movimentações</option>
                <option value="synthetic">Sintética — agrupa categorias</option>
              </select>
            </div>
            <div>
              <label className="form-label" htmlFor="category-parent">
                Categoria superior
              </label>
              <select
                className="form-select"
                id="category-parent"
                name="parent_id"
                disabled={synthetic}
                value={form.data.parent_id}
                onChange={(event) => form.setData('parent_id', event.target.value)}
              >
                <option value="">Sem categoria superior</option>
                {availableParents.map((parent) => (
                  <option key={parent.id} value={parent.id}>
                    {parent.transaction_type === 'income' ? 'Receitas' : 'Despesas'} · {parent.name}
                  </option>
                ))}
              </select>
              <small className="form-text">
                Subcategorias podem pertencer a um grupo sintético do mesmo tipo.
              </small>
            </div>
          </div>
          <DrawerFooter
            note="Somente categorias analíticas recebem movimentos."
            onCancel={drawer.requestClose}
          >
            <button className="btn btn-primary" type="submit" disabled={form.processing}>
              Salvar categoria
            </button>
          </DrawerFooter>
        </form>
      </Drawer>
    </AppLayout>
  );
}
