import test from 'node:test'
import assert from 'node:assert/strict'
import { canRequest, canVisit, selectAuthorizedScope } from '../src/security/access.js'

test('unknown, ungranted and quarantined pages are hidden', () => {
  for (const role of ['admin', 'test_lead', 'tester', 'viewer', 'unknown']) {
    const user = { role, capabilities: [] }
    assert.equal(canVisit(user, '/cases'), false)
    assert.equal(canVisit(user, '/settings/env-config'), false)
    assert.equal(canVisit(user, '/automation/tasks'), false)
    assert.equal(canVisit(user, '/workbench'), false)
    assert.equal(canVisit(user, '/access'), true)
  }
})

test('report scope and export grants are independent and exact', () => {
  const user = { role: 'viewer', capabilities: [{ method: 'GET', path: '/api/reports/plan/12' }] }
  assert.equal(canVisit(user, '/reports/12'), true)
  assert.equal(canVisit(user, '/reports/13'), false)
  assert.equal(canVisit(user, '/plans/12'), false)
  assert.equal(canRequest(user, 'GET', '/api/reports/plan/12/export'), false)
  assert.equal(canRequest(user, 'POST', '/api/reports/plan/12'), false)
  user.capabilities = []
  assert.equal(canVisit(user, '/reports/12'), false)
})

test('case view, create and edit each require their own capability', () => {
  const user = { role: 'tester', capabilities: [{ method: 'GET', path: '/api/test-cases' }] }
  assert.equal(canVisit(user, '/cases'), true)
  assert.equal(canVisit(user, '/cases/new'), false)
  assert.equal(canVisit(user, '/cases/1/edit'), false)
  user.capabilities.push({ method: 'PUT', path: '/api/test-cases/1' })
  assert.equal(canVisit(user, '/cases/1/edit'), false)
  user.capabilities.push({ method: 'GET', path: '/api/test-cases/1' })
  assert.equal(canVisit(user, '/cases/1/edit'), true)
  assert.equal(canVisit(user, '/cases/2/edit'), false)
})

test('metadata and audit respect the role ceiling even with stale capabilities', () => {
  for (const role of ['admin', 'test_lead', 'tester', 'viewer', 'unknown']) {
    const user = { role, capabilities: [
      { method: 'GET', path: '/api/env-configs/metadata' },
      { method: 'GET', path: '/api/env-configs' },
      { method: 'GET', path: '/api/audit-events' },
      { method: 'GET', path: '/api/test-cases' },
    ] }
    assert.equal(canVisit(user, '/settings/env-metadata'), ['admin', 'test_lead'].includes(role))
    assert.equal(canVisit(user, '/settings/audit'), ['admin', 'test_lead'].includes(role))
    assert.equal(canVisit(user, '/settings/env-config'), role === 'admin')
    assert.equal(canVisit(user, '/cases'), ['admin', 'test_lead', 'tester'].includes(role))
  }
})

test('scope selection only uses current memberships and read scope hides mutations', () => {
  const scopes = [{ id: 1, permission: 'write' }, { id: 2, permission: 'read' }]
  assert.equal(selectAuthorizedScope(scopes, '2').id, 2)
  assert.equal(selectAuthorizedScope(scopes, '999').id, 1)
  assert.equal(selectAuthorizedScope([], '1'), null)
  assert.equal(selectAuthorizedScope([{ id: 9, permission: 'unknown' }], '9'), null)
  const user = { role: 'tester', scopes, scope_permission: 'read', capabilities: [
    { method: 'GET', path: '/api/test-cases' }, { method: 'POST', path: '/api/test-cases' },
  ] }
  assert.equal(canVisit(user, '/cases'), true)
  assert.equal(canVisit(user, '/cases/new'), false)
  user.scope_permission = ''
  assert.equal(canVisit(user, '/cases'), false)
})
