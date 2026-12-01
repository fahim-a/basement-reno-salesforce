import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: './',
  build: {
    outDir: '../dist/timeline',
    emptyOutDir: false,
  },
  server: {
    proxy: {
      '/api': 'http://localhost:8090',
      '/photos': 'http://localhost:8090',
      '/data.js': 'http://localhost:8090',
    },
  },
});
