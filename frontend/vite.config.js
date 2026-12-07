import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// O Robyn serve /static a partir de ../static; o build vai para ../static/build com um
// manifesto que o adaptador Inertia (src/fincore/presentation/inertia.py) lê para montar
// as tags <script>/<link> e a versão dos assets.
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  base: '/static/build/',
  publicDir: false,
  build: {
    outDir: '../static/build',
    emptyOutDir: true,
    manifest: true,
    // Mapas de código só no build de desenvolvimento (npm run dev).
    sourcemap: mode === 'development',
    rollupOptions: {
      input: 'src/main.jsx',
    },
  },
}));
