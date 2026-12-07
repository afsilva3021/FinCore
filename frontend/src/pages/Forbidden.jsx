import { Head, Link } from '@inertiajs/react';

export default function Forbidden({ message }) {
  return (
    <main className="container py-5 forbidden-page">
      <Head title="Acesso negado" />
      <div className="alert alert-warning" role="alert">
        <h1 className="h4">Ação não permitida</h1>
        <p className="mb-3">{message}</p>
        <Link className="btn btn-primary" href="/dashboard">
          Voltar para a visão geral
        </Link>
      </div>
    </main>
  );
}
