import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from 'react-router/dom'
import { createRouter } from './App'
import { CatalogProvider } from './data/CatalogProvider'
import { LibraryProvider } from './data/LibraryProvider'
import './styles/index.css'

const router = createRouter()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <CatalogProvider>
      <LibraryProvider>
        <RouterProvider router={router} />
      </LibraryProvider>
    </CatalogProvider>
  </StrictMode>,
)
