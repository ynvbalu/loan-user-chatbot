import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import training from '../loan-user-agentic-python-service/knowledge_base/manifest.json' with { type: 'json' };

// Bundle only the public policy references needed to check a returned citation.
const policyLibrary = {
  as_of: training.as_of,
  editions: training.documents
    .filter(d => d.classification === 'public-training' && d.basis === 'fictional' &&
      ['DOC-012', 'SLA-009', 'RISK-008', 'AUTH-007'].includes(d.document_id))
    .map(d => ({
      document_id: d.document_id, version: d.version, status: d.status,
      effective_from: d.effective_from, effective_until: d.effective_until ?? null,
      review_due: d.review_due ?? null, sections: d.sections, section_pages: d.section_pages,
    })),
};

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  define: { __POLICY_LIBRARY__: JSON.stringify(policyLibrary) },
  server: {
    port: 3001,
    open: true,
    strictPort: true,
    host: true,
    cors: {
      origin: ['http://localhost:3001'],
      methods: ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'],
      credentials: true
    }
  },
  build: {
    outDir: 'build',
    sourcemap: true,
    minify: 'terser',
    terserOptions: {
      compress: {
        drop_console: true,
        drop_debugger: true
      }
    }
  },
  preview: {
    port: 3001,
    strictPort: true,
    host: true
  }
});
