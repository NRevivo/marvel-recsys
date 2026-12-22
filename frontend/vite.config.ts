import { createReadStream, existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Connect, type Plugin } from 'vite'

/**
 * Serves TMDB artwork from data/images (filled by scripts/fetch_artwork.py) at /artwork/...
 * The images are copyrighted and gitignored, so they are read from data/ instead of being
 * copied into public/. A missing file gives a 404 and the UI falls back to the color card.
 * In production the API will serve these files (milestone 8).
 */
function artwork(): Plugin {
  const imagesDir = fileURLToPath(new URL('../data/images', import.meta.url))
  const serve: Connect.NextHandleFunction = (req, res, next) => {
    const url = req.url?.split('?')[0] ?? ''
    if (!url.startsWith('/artwork/')) return next()
    const file = path.normalize(path.join(imagesDir, url.slice('/artwork/'.length)))
    // Refuse paths that climb out of data/images (e.g. /artwork/../../.env).
    if (!file.startsWith(imagesDir + path.sep) || !existsSync(file)) {
      res.statusCode = 404
      return res.end()
    }
    res.setHeader('Content-Type', 'image/jpeg')
    res.setHeader('Cache-Control', 'public, max-age=86400')
    createReadStream(file).pipe(res)
  }
  return {
    name: 'tmdb-artwork',
    configureServer: (server) => void server.middlewares.use(serve),
    configurePreviewServer: (server) => void server.middlewares.use(serve),
  }
}

export default defineConfig({
  plugins: [react(), tailwindcss(), artwork()],
  // src/data/catalog.ts imports data/processed/app_catalog.json, outside the frontend folder.
  server: { fs: { allow: ['.', '../data/processed'] } },
})
