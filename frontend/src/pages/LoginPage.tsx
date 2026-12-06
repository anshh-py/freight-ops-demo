import { useState } from 'react';
import type { FormEvent } from 'react';
import { useNavigate, Navigate } from 'react-router-dom';
import { Info, Loader2, Lock, Truck, User as UserIcon } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { getErrorMessage } from '../services/api';

export default function LoginPage() {
  const { user, initializing, signIn } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!initializing && user) {
    return <Navigate to="/" replace />;
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await signIn(username.trim(), password);
      navigate('/', { replace: true });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100 px-4">
      <div className="w-full max-w-md">
        <div className="mb-8 flex flex-col items-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-brand-600 text-white">
            <Truck className="h-7 w-7" />
          </div>
          <h1 className="mt-4 text-2xl font-bold text-slate-800">FleetParts</h1>
          <p className="text-sm text-slate-500">Operations Demo</p>
        </div>

        <div className="card p-6">
          <h2 className="text-lg font-semibold text-slate-800">Sign in</h2>
          <p className="mt-1 text-sm text-slate-500">Use the demo account shown below.</p>

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div>
              <label htmlFor="username" className="label">Username</label>
              <div className="relative">
                <UserIcon className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  id="username"
                  className="input pl-9"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  autoComplete="username"
                  required
                />
              </div>
            </div>

            <div>
              <label htmlFor="password" className="label">Password</label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  id="password"
                  type="password"
                  className="input pl-9"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  required
                />
              </div>
            </div>

            {error && (
              <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                {error}
              </div>
            )}

            <button type="submit" className="btn-primary w-full" disabled={busy}>
              {busy ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Signing in…
                </>
              ) : (
                'Sign in'
              )}
            </button>
          </form>
        </div>

        <div className="card mt-4 flex items-start gap-3 border-brand-200 bg-brand-50 p-4">
          <Info className="mt-0.5 h-5 w-5 flex-shrink-0 text-brand-600" />
          <div className="text-xs text-slate-600">
            <p className="font-semibold text-slate-700">Demo credentials</p>
            <p className="mt-1">
              Username: <code className="rounded bg-white px-1 py-0.5 font-mono">admin</code>
              <br />
              Password: <code className="rounded bg-white px-1 py-0.5 font-mono">demo123</code>
            </p>
            <p className="mt-2 leading-relaxed text-slate-500">
              This is a fictional demonstration login. It is <strong>not</strong> production
              security — no real credentials are used anywhere in this app.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
