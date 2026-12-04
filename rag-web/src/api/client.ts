import axios from 'axios'

// All requests go to /api — Vite proxies them to http://127.0.0.1:8000 in dev.
const client = axios.create({ baseURL: '/api' })

export default client
