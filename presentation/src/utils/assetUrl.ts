/// <reference types="vite/client" />

declare global {
  interface Window {
    __INLINE_ASSETS__?: Record<string, string>;
  }
}

/**
 * Resolves static public assets (`/models/...`, `/brand/...`) across:
 * 1. Standalone single-file offline HTML (`window.__INLINE_ASSETS__` data URIs, works on `file://`)
 * 2. GitHub Pages / subpath deployments (`import.meta.env.BASE_URL` with `base: './'`)
 * 3. Local Vite dev / preview server
 */
export function assetUrl(rawPath: string): string {
  const cleanKey = rawPath.replace(/^\.?\//, '').split('?')[0];
  if (typeof window !== 'undefined' && window.__INLINE_ASSETS__ && window.__INLINE_ASSETS__[cleanKey]) {
    return window.__INLINE_ASSETS__[cleanKey];
  }
  const base = import.meta.env.BASE_URL || './';
  const normalizedBase = base.endsWith('/') ? base : `${base}/`;
  return `${normalizedBase}${cleanKey}`;
}
