import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The app only knows its own address. Here Vite forwards the API's paths to the server on this
// computer (`docker compose up`); in production the web host does the same.
const api = process.env.API_URL ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { '/api': api, '/artwork': api } }, // `vite preview` uses the same
})
