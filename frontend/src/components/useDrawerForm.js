import { useCallback, useState } from 'react';
import { useConfirm } from './ConfirmProvider';

// Liga um drawer a um formulário do Inertia: ao fechar com alterações não salvas, pede
// confirmação no modal da interface e descarta os dados digitados.
//
// Os envios usam SUBMIT_OPTIONS: com erro, o estado da página é mantido (drawer aberto e
// dados digitados); com sucesso, a página é montada de novo com os dados atualizados.
export const SUBMIT_OPTIONS = { preserveScroll: true, preserveState: 'errors' };
export default function useDrawerForm(form, { initiallyOpen = false } = {}) {
  const confirm = useConfirm();
  const [open, setOpen] = useState(initiallyOpen);

  const openDrawer = useCallback(() => setOpen(true), []);

  const closeDrawer = useCallback(
    async ({ force = false } = {}) => {
      if (form.processing) return false;
      if (!force && form.isDirty) {
        const discard = await confirm({
          title: 'Alterações não salvas',
          message: 'Você tem alterações não salvas. Deseja mesmo sair?',
          confirmText: 'Descartar alterações',
          variant: 'danger',
        });
        if (!discard) return false;
      }
      form.reset();
      form.clearErrors();
      setOpen(false);
      return true;
    },
    [confirm, form],
  );

  const requestClose = useCallback(() => {
    closeDrawer();
  }, [closeDrawer]);

  return { open, openDrawer, closeDrawer, requestClose };
}
