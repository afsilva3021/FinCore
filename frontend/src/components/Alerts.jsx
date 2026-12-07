export function ErrorAlert({ message, className = '' }) {
  if (!message) return null;
  return (
    <div className={`alert alert-danger ${className}`} role="alert">
      {message}
    </div>
  );
}

export function SuccessAlert({ message, className = '' }) {
  if (!message) return null;
  return (
    <div className={`alert alert-success ${className}`} role="status">
      {message}
    </div>
  );
}

export function EmptyState({ icon, title, children, className = '' }) {
  return (
    <div className={`finance-empty ${className}`}>
      <span>{icon}</span>
      <strong>{title}</strong>
      <small>{children}</small>
    </div>
  );
}
