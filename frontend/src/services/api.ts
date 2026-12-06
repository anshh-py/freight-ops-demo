import axios, { AxiosError } from 'axios';

export const TOKEN_KEY = 'fleetparts_token';

// All requests go to '/api/...', which the Vite dev server proxies to the
// FastAPI backend on port 8000 (see vite.config.ts).
export const api = axios.create({
  baseURL: '/api',
  timeout: 15000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    // On 401, clear auth state and redirect to login (unless already there).
    if (error.response?.status === 401) {
      localStorage.removeItem(TOKEN_KEY);
      if (window.location.pathname !== '/login') {
        window.location.assign('/login');
      }
    }
    return Promise.reject(error);
  }
);

/** Extract a human-readable message from an Axios error. */
export function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as { detail?: string } | undefined;
    if (data?.detail) {
      return data.detail;
    }
    if (error.response?.status === 401) {
      return 'Session expired. Please sign in again.';
    }
    return error.message || 'Request failed';
  }
  return 'An unexpected error occurred';
}
