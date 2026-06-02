import { Link, useLocation, useNavigate } from 'react-router-dom';
import { clearToken } from '../api';

export default function Layout({ children }: { children: React.ReactNode }) {
  const location = useLocation();
  const navigate = useNavigate();

  const nav = [
    { to: '/', label: 'Dashboard' },
    { to: '/build', label: 'Build Curriculum' },
    { to: '/quiz', label: 'Quiz' },
  ];

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100">
      <header className="border-b border-gray-800 bg-gray-900/80 backdrop-blur sticky top-0 z-10">
        <div className="max-w-5xl mx-auto px-4 flex items-center justify-between h-14">
          <Link to="/" className="text-lg font-semibold text-white">
            LearnApp
          </Link>
          <nav className="flex gap-1">
            {nav.map((n) => (
              <Link
                key={n.to}
                to={n.to}
                className={`px-3 py-1.5 rounded-md text-sm transition-colors ${
                  location.pathname === n.to
                    ? 'bg-indigo-600 text-white'
                    : 'text-gray-400 hover:text-white hover:bg-gray-800'
                }`}
              >
                {n.label}
              </Link>
            ))}
            <button
              onClick={() => { clearToken(); navigate('/login'); }}
              className="px-3 py-1.5 rounded-md text-sm text-gray-500 hover:text-white hover:bg-gray-800 ml-2"
            >
              Logout
            </button>
          </nav>
        </div>
      </header>
      <main className="max-w-5xl mx-auto px-4 py-6">{children}</main>
    </div>
  );
}
