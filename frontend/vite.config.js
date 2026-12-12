import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/test/setup.js',
    css: true,
  },
  server: {
    host: true, // bind to 0.0.0.0 so the phone can reach it
    proxy: {
      '/api': 'http://localhost:5001',
    },
  },
  build: {
    // Target modern browsers — avoids legacy polyfill overhead
    target: 'esnext',
    rollupOptions: {
      output: {
        manualChunks: {
          // React changes rarely; isolate it so app-code updates don't
          // bust the React cache in returning visitors' browsers.
          'react-vendor': ['react', 'react-dom'],
        },
      },
    },
  },
});
