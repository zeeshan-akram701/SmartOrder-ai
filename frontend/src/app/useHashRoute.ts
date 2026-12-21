import { useEffect, useState } from 'react'

// A tiny router: the page is chosen from the part of the URL after '#'.
//   #/                      -> new order
//   #/orders                -> all recent orders
//   #/drafts/<id>           -> review & edit
//   #/drafts/<id>/receipt   -> receipt + PNG download
//   #/requests/<id>/check   -> check the text read from a voice note or photo
export type Route =
  | { name: 'home' }
  | { name: 'orders' }
  | { name: 'review'; draftId: string }
  | { name: 'receipt'; draftId: string }
  | { name: 'check'; requestId: string }

export function parseHash(hash: string): Route {
  const parts = hash.replace(/^#\/?/, '').split('/').filter(Boolean)
  if (parts[0] === 'orders') return { name: 'orders' }
  if (parts[0] === 'requests' && parts[1]) return { name: 'check', requestId: parts[1] }
  if (parts[0] === 'drafts' && parts[1]) {
    return parts[2] === 'receipt'
      ? { name: 'receipt', draftId: parts[1] }
      : { name: 'review', draftId: parts[1] }
  }
  return { name: 'home' }
}

export function navigate(path: string) {
  window.location.hash = path
  window.scrollTo({ top: 0 })
}

export function useHashRoute(): Route {
  const [route, setRoute] = useState(() => parseHash(window.location.hash))
  useEffect(() => {
    const onChange = () => setRoute(parseHash(window.location.hash))
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return route
}
