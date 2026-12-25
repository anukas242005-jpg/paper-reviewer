Third-party libraries, loaded only by the "Improve" page. Do not edit them by hand.

- `pdf.js`, `pdf.worker.js`: pdfjs-dist 6.5.438, the legacy minified build, renamed from `.mjs`. Apache-2.0.
- `anthropic.js`: @anthropic-ai/sdk 1.25.0, bundled with esbuild 0.28.2 from
  `export { default as Anthropic } from "@anthropic-ai/sdk";` using
  `--bundle --minify --format=esm --platform=browser --legal-comments=inline`.
