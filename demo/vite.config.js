import { defineConfig } from 'vite'

// 5181: the other decks own 5175–5180, so every deck can be served at once.
export default defineConfig({
  base: './',
  // The deck loads its stills from ./public/… as ordinary files.
  publicDir: false,
  server: { port: 5181, strictPort: true },
  preview: { port: 5181, strictPort: true },
})
