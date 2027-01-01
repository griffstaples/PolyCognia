import { Link, NavLink, useNavigate } from 'react-router-dom';
import { clearToken } from '../api';
import Logo from './Logo';

const nav = [
  { to: '/', label: 'Chat' },
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/build', label: 'New curriculum' },
  { to: '/exam', label: 'Exam' },
  { to: '/homework', label: 'Homework' },
  { to: '/knowledge', label: 'Knowledge' },
];

export default function Layout({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-white/[0.06] bg-stone-950/70 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-5xl items-center gap-6 px-4">
          <Link to="/" className="flex items-center gap-2.5">
            <Logo />
            <span className="font-display text-xl font-medium tracking-tight text-stone-50">Polycognia</span>
          </Link>
          <nav className="-mx-1 flex flex-1 gap-1 overflow-x-auto px-1">
            {nav.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                end
                className={({ isActive }) =>
                  `whitespace-nowrap rounded-lg px-3 py-1.5 text-sm transition-colors ${
                    isActive
                      ? 'bg-amber-400/10 text-amber-200 ring-1 ring-inset ring-amber-400/20'
                      : 'text-stone-400 hover:bg-white/[0.05] hover:text-stone-100'
                  }`
                }
              >
                {n.label}
              </NavLink>
            ))}
          </nav>
          <NavLink
            to="/profile"
            className={({ isActive }) =>
              `text-sm transition-colors ${isActive ? 'text-amber-200' : 'text-stone-400 hover:text-stone-100'}`
            }
          >
            Profile
          </NavLink>
          <button
            onClick={() => { clearToken(); navigate('/login'); }}
            className="text-sm text-stone-500 transition-colors hover:text-stone-200"
          >
            Log out
          </button>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-10">{children}</main>
    </div>
  );
}
