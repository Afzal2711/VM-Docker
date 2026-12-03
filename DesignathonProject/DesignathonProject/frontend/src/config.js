// The only place the backend address is read. Set VITE_API_BASE_URL in frontend/.env (see .env.example).
function withoutTrailingSlash(value) {
  let text = value.trim()
  while (text.endsWith('/')) text = text.slice(0, -1)
  return text
}

const configured = import.meta.env.VITE_API_BASE_URL
const productionDefault = import.meta.env.PROD ? 'https://aegis-docker.onrender.com' : ''

if (!configured && !productionDefault) {
  console.error('VITE_API_BASE_URL is not set. Copy frontend/.env.example to frontend/.env and restart the dev server.')
}

export const API_BASE_URL = withoutTrailingSlash(configured || productionDefault)
