import { useEffect, useRef, useState } from 'react';

const FOCUSABLE =
  'a[href], button:not(:disabled), input:not(:disabled):not([type="hidden"]), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])';

// Painel lateral (drawer) com animação, foco preso, Esc e clique no fundo para fechar.
// Quem decide se pode fechar (alterações não salvas) é `onRequestClose`.
export default function Drawer({
  id,
  open,
  onRequestClose,
  eyebrow,
  title,
  description,
  className = '',
  children,
}) {
  const [mounted, setMounted] = useState(open);
  const [visible, setVisible] = useState(false);
  const panelRef = useRef(null);
  const returnFocusRef = useRef(null);

  useEffect(() => {
    if (open) {
      returnFocusRef.current = document.activeElement;
      setMounted(true);
      document.body.classList.add('drawer-open');
      const frame = window.requestAnimationFrame(() => setVisible(true));
      const focusTimer = window.setTimeout(() => {
        panelRef.current?.querySelector(FOCUSABLE.replace('a[href], ', ''))?.focus();
      }, 40);
      return () => {
        window.cancelAnimationFrame(frame);
        window.clearTimeout(focusTimer);
      };
    }
    setVisible(false);
    if (!mounted) return undefined;
    document.body.classList.remove('drawer-open');
    const hideTimer = window.setTimeout(() => {
      setMounted(false);
      returnFocusRef.current?.focus?.();
    }, 240);
    return () => window.clearTimeout(hideTimer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  useEffect(() => () => document.body.classList.remove('drawer-open'), []);

  useEffect(() => {
    if (!open) return undefined;
    const onKeyDown = (event) => {
      if (document.querySelector('.fincore-confirm-modal')) return;
      if (event.key === 'Escape') {
        event.preventDefault();
        onRequestClose();
        return;
      }
      if (event.key !== 'Tab' || !panelRef.current) return;
      const focusable = [...panelRef.current.querySelectorAll(FOCUSABLE)].filter(
        (element) => element.offsetParent !== null,
      );
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [open, onRequestClose]);

  return (
    <>
      <div
        className={`movement-drawer-backdrop${visible ? ' is-open' : ''}`}
        hidden={!mounted}
        onClick={onRequestClose}
      />
      <aside
        id={id}
        ref={panelRef}
        className={`movement-drawer ${className}${visible ? ' is-open' : ''}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby={`${id}-title`}
        aria-hidden={!open}
        hidden={!mounted}
      >
        <div className="movement-drawer-header">
          <div>
            <span className="eyebrow">{eyebrow}</span>
            <h2 id={`${id}-title`}>{title}</h2>
            {description && <p>{description}</p>}
          </div>
          <button
            className="drawer-close"
            type="button"
            onClick={onRequestClose}
            aria-label="Fechar painel"
          >
            ×
          </button>
        </div>
        {children}
      </aside>
    </>
  );
}

export function DrawerFooter({ note, onCancel, children }) {
  return (
    <div className="movement-drawer-footer">
      <span>{note}</span>
      <div className="movement-drawer-actions">
        {onCancel && (
          <button className="btn btn-outline-secondary" type="button" onClick={onCancel}>
            Cancelar
          </button>
        )}
        {children}
      </div>
    </div>
  );
}
