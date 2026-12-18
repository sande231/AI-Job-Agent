import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
// Inter, self-hosted (no request to an outside font service).
import '@fontsource-variable/inter'
import './styles/tokens.css'
import './index.css'
import './styles/ui.css'
import './styles/layout.css'
import './styles/dashboard.css'
import './styles/discover.css'
import './styles/applications.css'
import './styles/preparation.css'
import './styles/interviews.css'
import './styles/profile.css'
import './styles/evidence.css'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
