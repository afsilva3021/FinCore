import { router } from '@inertiajs/react';
import { useState } from 'react';
import { useConfirm } from './ConfirmProvider';

// Ação de escrita simples (liquidar, estornar, ativar...). Mantém <form method="post"> para
// a regra de CSS do perfil somente leitura e envia pelo Inertia, com confirmação opcional.
export default function ActionForm({
  action,
  data = {},
  confirm: confirmation,
  className = '',
  children,
  buttonClassName = 'btn btn-sm btn-outline-secondary',
}) {
  const confirm = useConfirm();
  const [processing, setProcessing] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    if (processing) return;
    if (confirmation) {
      const accepted = await confirm({
        title: confirmation.title ?? 'Confirmar ação',
        message: confirmation.message,
        confirmText: confirmation.confirmText ?? 'Confirmar',
        variant: confirmation.variant ?? 'danger',
      });
      if (!accepted) return;
    }
    router.post(action, data, {
      preserveScroll: true,
      preserveState: 'errors',
      onStart: () => setProcessing(true),
      onFinish: () => setProcessing(false),
    });
  };

  return (
    <form method="post" action={action} className={className} onSubmit={submit}>
      <button className={buttonClassName} type="submit" disabled={processing}>
        {children}
      </button>
    </form>
  );
}
