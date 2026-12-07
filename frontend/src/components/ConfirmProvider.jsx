import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';

// Modal de confirmação da interface (substitui window.confirm/alert, que não são usados).
const ConfirmContext = createContext(async () => false);

export function useConfirm() {
  return useContext(ConfirmContext);
}

export function ConfirmProvider({ children }) {
  const [dialog, setDialog] = useState(null);
  const acceptRef = useRef(null);
  const resolverRef = useRef(null);
  const returnFocusRef = useRef(null);

  const confirm = useCallback(
    ({ title = 'Confirmar ação', message = '', confirmText = 'Confirmar', variant = 'primary' }) =>
      new Promise((resolve) => {
        returnFocusRef.current = document.activeElement;
        resolverRef.current = resolve;
        setDialog({ title, message, confirmText, danger: variant === 'danger' });
      }),
    [],
  );

  const finish = useCallback((accepted) => {
    const resolve = resolverRef.current;
    resolverRef.current = null;
    setDialog(null);
    resolve?.(accepted);
    window.setTimeout(() => returnFocusRef.current?.focus?.(), 0);
  }, []);

  useEffect(() => {
    if (!dialog) return undefined;
    acceptRef.current?.focus();
    const onKeyDown = (event) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        finish(false);
      }
    };
    document.addEventListener('keydown', onKeyDown, true);
    document.body.classList.add('modal-open');
    return () => {
      document.removeEventListener('keydown', onKeyDown, true);
      document.body.classList.remove('modal-open');
    };
  }, [dialog, finish]);

  return (
    <ConfirmContext.Provider value={confirm}>
      {children}
      {dialog && (
        <>
          <div
            className={`modal fade show d-block fincore-confirm-modal${dialog.danger ? ' is-danger' : ''}`}
            id="fincoreConfirmModal"
            tabIndex={-1}
            role="dialog"
            aria-modal="true"
            aria-labelledby="fincoreConfirmTitle"
            aria-describedby="fincoreConfirmMessage"
            onMouseDown={(event) => event.target === event.currentTarget && finish(false)}
          >
            <div className="modal-dialog modal-dialog-centered">
              <div className="modal-content">
                <div className="modal-header">
                  <span className="confirm-modal-icon" aria-hidden="true">
                    {dialog.danger ? '!' : '?'}
                  </span>
                  <div className="confirm-modal-heading">
                    <h2 className="modal-title" id="fincoreConfirmTitle">
                      {dialog.title}
                    </h2>
                    <span>FinCore</span>
                  </div>
                  <button
                    type="button"
                    className="btn-close"
                    aria-label="Fechar"
                    onClick={() => finish(false)}
                  />
                </div>
                <div className="modal-body" id="fincoreConfirmMessage">
                  {dialog.message}
                </div>
                <div className="modal-footer">
                  <button type="button" className="btn btn-light" onClick={() => finish(false)}>
                    Cancelar
                  </button>
                  <button
                    type="button"
                    ref={acceptRef}
                    className={`btn ${dialog.danger ? 'btn-danger' : 'btn-primary'}`}
                    onClick={() => finish(true)}
                  >
                    {dialog.confirmText}
                  </button>
                </div>
              </div>
            </div>
          </div>
          <div className="modal-backdrop fade show" />
        </>
      )}
    </ConfirmContext.Provider>
  );
}
