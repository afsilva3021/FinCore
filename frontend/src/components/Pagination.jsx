import { Link } from '@inertiajs/react';

export default function Pagination({ pagination }) {
  if (!pagination || (!pagination.previous_url && !pagination.next_url)) return null;
  return (
    <nav
      className="d-flex justify-content-between align-items-center mt-3 pagination-nav"
      aria-label="Paginação"
    >
      {pagination.previous_url ? (
        <Link className="btn btn-sm btn-outline-secondary" href={pagination.previous_url} rel="prev">
          ← Mais recentes
        </Link>
      ) : (
        <span />
      )}
      <span className="text-secondary small">Página {pagination.number}</span>
      {pagination.next_url ? (
        <Link className="btn btn-sm btn-outline-secondary" href={pagination.next_url} rel="next">
          Mais antigos →
        </Link>
      ) : (
        <span />
      )}
    </nav>
  );
}
