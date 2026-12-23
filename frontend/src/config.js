// Backend adresi, yayında VITE_API_URL ile verilir
export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')
