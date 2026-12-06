import { api, TOKEN_KEY } from './api';
import type { AuthToken, User } from '../types';

export async function login(username: string, password: string): Promise<AuthToken> {
  const { data } = await api.post<AuthToken>('/auth/login', { username, password });
  localStorage.setItem(TOKEN_KEY, data.access_token);
  return data;
}

export async function fetchMe(): Promise<User> {
  const { data } = await api.get<User>('/auth/me');
  return data;
}

export function logout(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
