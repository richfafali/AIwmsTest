import { useAuthStore } from '../stores/auth'
import { canRequest } from './access'

export function useAccess() {
  const auth = useAuthStore()
  return (method, path) => canRequest(auth.user, method, path)
}
