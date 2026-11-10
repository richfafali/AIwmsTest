import http from './http'

export const authApi = {
  login: (username, password) => http.post('/auth/login', { username, password }),
  register: (username, password, display_name) => http.post('/auth/register', { username, password, display_name }),
  me: () => http.get('/auth/me'),
}
