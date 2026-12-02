import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClientProvider } from '@tanstack/react-query'
import './index.css'
import App from './App.jsx'
import { queryClient } from './api/queryClient'
import { installClientErrorReporting, reportClientError } from './api/clientLog'

installClientErrorReporting()

createRoot(document.getElementById('root'), {
  onUncaughtError: error => reportClientError(error, { source: 'react' }),
  onRecoverableError: error => reportClientError(error, { level: 'warning', source: 'react' }),
}).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>
  </StrictMode>,
)
