import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'
import tailwindcss from '@tailwindcss/vite'

const DEFAULT_PRODUCTION_API_URL = 'https://aegis-docker.onrender.com'

// Content-Security-Policy for the production build only: the dev server's hot reload needs inline scripts.
// Scripts only from this origin, network calls only to this origin and the API, PDFs opened as blob: URLs.
// frame-ancestors cannot be set from a <meta> tag, so the web server should also send
// `Content-Security-Policy: frame-ancestors 'none'` and `X-Frame-Options: DENY`.
function contentSecurityPolicy(apiBaseUrl) {
  const api = apiBaseUrl ? new URL(apiBaseUrl) : null
  const socket = api ? `${api.protocol === 'https:' ? 'wss:' : 'ws:'}//${api.host}` : ''
  const policy = [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com",
    "img-src 'self' data: blob:",
    `connect-src 'self' ${api ? api.origin : ''} ${socket}`.trim(),
    "object-src 'self' blob:",
    "frame-src 'self' blob:",
    "base-uri 'self'",
    "form-action 'self'",
  ].join('; ')
  return {
    name: 'aegis-content-security-policy',
    apply: 'build',
    transformIndexHtml: () => [{ tag: 'meta', attrs: { 'http-equiv': 'Content-Security-Policy', content: policy }, injectTo: 'head-prepend' }],
  }
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiBaseUrl = env.VITE_API_BASE_URL || (mode === 'production' ? DEFAULT_PRODUCTION_API_URL : '')
  return {
    plugins: [react(), tailwindcss(), contentSecurityPolicy(apiBaseUrl)],
    build: { sourcemap: false },
    test: { environment: 'jsdom', include: ['tests/**/*.test.{js,jsx}'], env: { VITE_API_BASE_URL: 'http://api.test' } },
  }
})
