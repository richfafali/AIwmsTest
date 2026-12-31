import test from 'node:test'
import assert from 'node:assert/strict'
import { canRequest, canVisit } from '../src/security/access.js'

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
  const user = { capabilities: [{ method: 'GET', path: '/api/test-cases' }] }
  assert.equal(canVisit(user, '/cases'), true)
  assert.equal(canVisit(user, '/cases/new'), false)
  assert.equal(canVisit(user, '/cases/1/edit'), false)
  user.capabilities.push({ method: 'PUT', path: '/api/test-cases/1' })
  assert.equal(canVisit(user, '/cases/1/edit'), true)
  assert.equal(canVisit(user, '/cases/2/edit'), false)
})
