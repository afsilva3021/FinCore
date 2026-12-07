import { useCallback, useState } from 'react';

// Tema claro/escuro salvo no navegador; /static/js/theme.js aplica a escolha antes da pintura.
export function useTheme() {
  const [dark, setDark] = useState(
    () => typeof document !== 'undefined' && document.documentElement.dataset.theme === 'dark',
  );
  const toggleTheme = useCallback(() => {
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem('fincore-theme', next);
    } catch {
      // Armazenamento indisponível: a preferência vale só nesta página.
    }
    setDark(next === 'dark');
  }, []);
  return { dark, toggleTheme };
}
