import { useState } from 'react';

// Campo de senha com botão de mostrar/ocultar (ícones do Font Awesome).
export default function PasswordInput({ className = '', groupClassName = '', feedback, ...props }) {
  const [visible, setVisible] = useState(false);
  return (
    <div className={`input-group ${groupClassName}`}>
      <input className={`form-control ${className}`} type={visible ? 'text' : 'password'} {...props} />
      <button
        className="btn btn-outline-secondary password-toggle"
        type="button"
        aria-label={visible ? 'Ocultar senha' : 'Mostrar senha'}
        aria-pressed={visible}
        onClick={() => setVisible((current) => !current)}
      >
        <i className={`fa-solid ${visible ? 'fa-eye' : 'fa-eye-slash'}`} aria-hidden="true" />
      </button>
      {feedback && <div className="invalid-feedback">{feedback}</div>}
    </div>
  );
}
