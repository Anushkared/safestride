import {defineConfig, loadEnv} from 'vite';
import react from '@vitejs/plugin-react';
import tailwind from '@tailwindcss/vite';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
export default defineConfig(({mode}) => {
  const env = loadEnv(mode, root, '');
  return {
    envDir: root,
    plugins: [react(), tailwind()],
    optimizeDeps: {include: ['react-leaflet', 'recharts']},
    server: { host: '127.0.0.1', port: 5173, strictPort: true,
      proxy: {'/api': {target: env.BACKEND_URL || 'http://127.0.0.1:5000'}}},
    test: {include: ['src/**/*.test.js']},
  };
});
