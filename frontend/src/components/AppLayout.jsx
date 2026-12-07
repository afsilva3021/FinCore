import { Head, Link, router, usePage } from '@inertiajs/react';
import { Fragment, useEffect, useState } from 'react';
import { rememberCsrf } from '../lib/csrf';
import { useTheme } from './useTheme';

const NAV_GROUPS = [
  {
    id: 'nav-finance',
    label: 'FINANÇAS',
    links: [
      { key: 'dashboard', href: '/dashboard', icon: '▦', label: 'Visão geral' },
      { key: 'transactions', href: '/transactions', icon: '⇄', label: 'Transações' },
      { key: 'payables', href: '/payables', icon: '↘', label: 'Contas a pagar' },
      { key: 'receivables', href: '/receivables', icon: '↗', label: 'Contas a receber' },
      { key: 'accounts', href: '/accounts', icon: '▤', label: 'Bancos e contas' },
      { key: 'categories', href: '/categories', icon: '◈', label: 'Categorias' },
      { key: 'customers', href: '/customers', icon: '♙', label: 'Clientes' },
      { key: 'suppliers', href: '/suppliers', icon: '▣', label: 'Fornecedores' },
    ],
  },
  {
    id: 'nav-management',
    label: 'GESTÃO',
    links: [
      { key: 'accounting', href: '/accounting', icon: '▧', label: 'Contabilidade' },
      { key: 'reconciliation', href: '/reconciliation', icon: '⟳', label: 'Conciliação' },
      { key: 'reports', href: '/reports', icon: '▥', label: 'Relatórios' },
      { key: 'integrations', href: '/integrations', icon: '⇢', label: 'Integrações' },
      { key: 'members', href: '/members', icon: '♟', label: 'Membros', ownerOnly: true },
    ],
  },
];

const initial = (text) => (text || '?').slice(0, 1).toUpperCase();

export default function AppLayout({ title, active, section, children }) {
  const { auth, csrf } = usePage().props;
  rememberCsrf(csrf);
  const name = auth?.user?.name ?? '';
  const organization = auth?.organization?.name ?? '';
  const readonly = auth ? !auth.can_write : false;
  const activeGroup = NAV_GROUPS.find((group) => group.links.some((link) => link.key === active));
  const [openGroup, setOpenGroup] = useState(activeGroup?.id ?? 'nav-finance');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { dark, toggleTheme } = useTheme();

  useEffect(() => {
    document.body.classList.remove('auth-body');
    document.body.classList.toggle('is-readonly', readonly);
  }, [readonly]);

  useEffect(() => {
    if (activeGroup) setOpenGroup(activeGroup.id);
  }, [activeGroup]);

  const logout = (event) => {
    event.preventDefault();
    router.post('/logout');
  };

  return (
    <div className="dashboard-layout">
      <Head title={title} />
      <aside className={`sidebar${sidebarOpen ? ' open' : ''}`} id="sidebar">
        <Link className="brand sidebar-brand" href="/dashboard">
          <span className="brand-mark">F</span>
          <span>FinCore</span>
        </Link>
        <div className="org-switch">
          <span className="org-avatar">{initial(organization)}</span>
          <span className="org-copy">
            <strong>{organization}</strong>
            <small>Organização</small>
          </span>
        </div>
        <nav className="main-nav" aria-label="Navegação principal">
          {NAV_GROUPS.map((group) => {
            const expanded = openGroup === group.id;
            const isCurrent = activeGroup?.id === group.id;
            return (
              <Fragment key={group.id}>
                <button
                  className={`nav-group-toggle${isCurrent ? ' is-current' : ''}`}
                  type="button"
                  aria-expanded={expanded}
                  aria-controls={group.id}
                  aria-current={isCurrent ? 'true' : undefined}
                  onClick={() => setOpenGroup(expanded ? null : group.id)}
                >
                  <span>{group.label}</span>
                  <i aria-hidden="true">⌄</i>
                </button>
                <div className="nav-group" id={group.id} hidden={!expanded}>
                  {group.links
                    .filter((link) => !link.ownerOnly || auth?.can_manage_members)
                    .map((link) => (
                      <Link
                        key={link.key}
                        className={`nav-link${link.key === active ? ' active' : ''}`}
                        aria-current={link.key === active ? 'page' : undefined}
                        href={link.href}
                        onClick={() => setSidebarOpen(false)}
                      >
                        <span>{link.icon}</span> {link.label}
                      </Link>
                    ))}
                </div>
              </Fragment>
            );
          })}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-profile">
            <span className="profile-avatar">{initial(name)}</span>
            <span>
              <strong>{name}</strong>
              <small>{auth?.role_label}</small>
            </span>
            <form method="post" action="/logout" onSubmit={logout}>
              <button className="logout-button" type="submit" aria-label="Sair" title="Sair">
                ↗
              </button>
            </form>
          </div>
        </div>
      </aside>
      <main className="main-content">
        <header className="topbar">
          <button
            className="menu-toggle"
            type="button"
            aria-label="Abrir menu"
            aria-expanded={sidebarOpen}
            aria-controls="sidebar"
            onClick={() => setSidebarOpen((current) => !current)}
          >
            ☰
          </button>
          <div className="breadcrumb-line">
            {active === 'dashboard' ? <span>Início</span> : <Link href="/dashboard">Início</Link>}
            <span className="crumb-separator">/</span>
            <strong>{section}</strong>
          </div>
          <div className="topbar-actions">
            <button
              className="theme-toggle"
              type="button"
              onClick={toggleTheme}
              aria-label={dark ? 'Ativar tema claro' : 'Ativar tema escuro'}
              title={dark ? 'Ativar tema claro' : 'Ativar tema escuro'}
            >
              <span aria-hidden="true">{dark ? '☀' : '☾'}</span>
            </button>
            <span className="demo-pill" title={name}>
              <i /> {name}
            </span>
            <span className="topbar-avatar">{initial(name)}</span>
          </div>
        </header>
        <div className="page-container">
          {readonly && (
            <div className="alert alert-info readonly-banner" role="status">
              Perfil somente leitura: você pode consultar, mas não alterar dados.
            </div>
          )}
          {children}
          <footer className="page-footer">
            <span>
              FinCore <span className="footer-dot">·</span> Gestão financeira
            </span>
            <span>Dados privados da organização.</span>
          </footer>
        </div>
      </main>
    </div>
  );
}

export function PageHeading({ eyebrow, title, description, children, className = '' }) {
  return (
    <div className={`page-heading transactions-page-heading ${className}`}>
      <div>
        <span className="eyebrow">{eyebrow}</span>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {children && <div className="transactions-header-actions">{children}</div>}
    </div>
  );
}
