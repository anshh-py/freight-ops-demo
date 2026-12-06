import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The frontend runs on http://localhost:5173. API calls are proxied to the
// local FastAPI backend on port 8000 so the browser only talks to the Vite
// origin (no CORS issues, matches the backend's CORS allow-list).
const BACKEND_TARGET = process.env.VITE_BACKEND_TARGET || 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: BACKEND_TARGET,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
});
