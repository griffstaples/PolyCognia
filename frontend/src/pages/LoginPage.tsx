import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { login, setToken } from '../api';
import Logo from '../components/Logo';

export default function LoginPage() {
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const res = await login(password);
      setToken(res.access_token);
      navigate('/');
    } catch {
      setError('Invalid password');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <form onSubmit={handleSubmit} className="fade-up w-full max-w-sm text-center">
        <Logo className="mx-auto size-14 drop-shadow-[0_0_32px_rgba(251,191,36,0.4)]" />
        <h1 className="mt-6 font-display text-4xl font-medium tracking-tight text-stone-50">Polycognia</h1>
        <p className="mt-2 font-display italic text-stone-400">Learn it well enough to explain it.</p>

        <div className="card mt-10 space-y-4 p-6 text-left">
          {error && <p className="error">{error}</p>}
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password"
            autoFocus
            className="field"
          />
          <button type="submit" disabled={loading} className="btn btn-primary w-full py-3">
            {loading ? <span className="loading">Logging in</span> : 'Log in'}
          </button>
        </div>
      </form>
    </div>
  );
}
