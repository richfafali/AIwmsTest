// Presentation only. The API rechecks account, role and exact grants.
export function canRequest(user, method, path) {
  return (user?.capabilities || []).some(grant => grant.method === method && grant.path === path)
}

export function canVisit(user, path) {
  if (path === '/access') return true
  const fixed = {
    '/dashboard': ['GET', '/api/dashboard/overview'],
    '/cases': ['GET', '/api/test-cases'],
    '/cases/new': ['POST', '/api/test-cases'],
    '/scenarios': ['GET', '/api/scenarios'],
    '/scenarios/new': ['POST', '/api/scenarios'],
    '/plans': ['GET', '/api/test-plans'],
    '/settings/env-config': ['GET', '/api/env-configs'],
  }
  if (fixed[path]) return canRequest(user, ...fixed[path])
  for (const [pattern, method, prefix] of [
    [/^\/cases\/(\d+)\/edit$/, 'PUT', '/api/test-cases/'],
    [/^\/scenarios\/(\d+)\/edit$/, 'PUT', '/api/scenarios/'],
    [/^\/plans\/(\d+)$/, 'GET', '/api/test-plans/'],
    [/^\/reports\/(\d+)$/, 'GET', '/api/reports/plan/'],
    [/^\/executions\/(\d+)$/, 'GET', '/api/executions'],
  ]) {
    const match = path.match(pattern)
    if (match) return canRequest(user, method, prefix + (prefix.endsWith('/') ? match[1] : ''))
  }
  return false
}
