// Presentation only. The API rechecks account, role and exact grants.
export function canRequest(user, method, path) {
  if (!['admin', 'test_lead', 'tester', 'viewer'].includes(user?.role)) return false
  if (Array.isArray(user.scopes) && !['read', 'write'].includes(user.scope_permission)) return false
  if (user.scope_permission === 'read' && !['GET', 'HEAD'].includes(method)) return false
  if (user.role === 'viewer' && !(method === 'GET' && /^\/api\/reports\/plan\/\d+(\/export)?$/.test(path))) return false
  if (path.startsWith('/api/audit-events') && !['admin', 'test_lead'].includes(user.role)) return false
  if (path.startsWith('/api/env-configs')) {
    const metadata = path === '/api/env-configs/metadata' || /^\/api\/env-configs\/\d+\/metadata$/.test(path)
    if (!(user.role === 'admin' || (user.role === 'test_lead' && metadata))) return false
  }
  return (user?.capabilities || []).some(grant => grant.method === method && grant.path === path)
}

export function selectAuthorizedScope(scopes, previous) {
  const valid = (scopes || []).filter(scope => Number.isSafeInteger(scope.id) && scope.id > 0 &&
    ['read', 'write'].includes(scope.permission))
  return valid.find(scope => String(scope.id) === String(previous)) || valid[0] || null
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
    '/settings/env-metadata': ['GET', '/api/env-configs/metadata'],
    '/settings/audit': ['GET', '/api/audit-events'],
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
    if (match) {
      const endpoint = prefix + (prefix.endsWith('/') ? match[1] : '')
      return canRequest(user, method, endpoint) && (method !== 'PUT' || canRequest(user, 'GET', endpoint))
    }
  }
  return false
}
