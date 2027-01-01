import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { backendOrigin, getConnector, getDashboard, getHealth, type Dashboard } from '../api';
import { MasteryBar, ScoreRing } from '../components/Score';

function greeting() {
  const hour = new Date().getHours();
  return hour < 5 ? 'Burning the midnight oil' : hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
}

export default function DashboardPage() {
  const [stats, setStats] = useState<Dashboard | null>(null);
  const [llmConfigured, setLlmConfigured] = useState(true);

  useEffect(() => {
    getDashboard().then(setStats);
    getHealth().then((h) => setLlmConfigured(h.llm_configured));
  }, []);

  if (!stats) return <p className="loading mt-10 text-stone-500">Loading</p>;

  // Average mastery over the curricula you've actually been assessed on.
  const assessed = stats.curricula.filter((c) => c.studied_count > 0);
  const avgMastery = assessed.length ? assessed.reduce((sum, c) => sum + c.mastery, 0) / assessed.length : null;
  const today = new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' });

  return (
    <div className="space-y-10">
      {!llmConfigured && (
        <div className="error">
          No OpenAI API key is set. Add <code>OPEN_AI_API_KEY=...</code> to <code>backend/.env</code> and restart the backend.
        </div>
      )}

      <div className="fade-up">
        <p className="eyebrow">{today}</p>
        <h1 className="page-title mt-2">{greeting()}.</h1>
      </div>

      {/* At a glance */}
      <div className="fade-up grid gap-4 sm:grid-cols-3" style={{ animationDelay: '60ms' }}>
        {stats.concepts_due > 0 ? (
          <Link
            to="/exam"
            className="group relative overflow-hidden rounded-2xl border border-amber-400/30 bg-gradient-to-br from-amber-400/20 via-amber-400/[0.07] to-transparent p-5 transition-all hover:-translate-y-0.5 hover:border-amber-400/50"
          >
            <p className="eyebrow text-amber-300/80">Due for review</p>
            <p className="mt-2 font-display text-4xl font-medium text-amber-100">{stats.concepts_due}</p>
            <p className="mt-1 text-sm text-amber-200/80">
              Start review <span className="inline-block transition-transform group-hover:translate-x-1">→</span>
            </p>
          </Link>
        ) : (
          <Stat label="Due for review" value="0" note="All caught up" />
        )}
        <Stat label="Concepts tracked" value={String(stats.concepts_studied)} note="in your knowledge model" />
        <div className="card flex items-center justify-between p-5">
          <div>
            <p className="eyebrow">Average mastery</p>
            <p className="mt-2 font-display text-4xl font-medium text-stone-50">
              {avgMastery === null ? '–' : `${Math.round(avgMastery * 100)}%`}
            </p>
            <p className="mt-1 text-sm text-stone-500">across assessed curricula</p>
          </div>
          {avgMastery !== null && <ScoreRing value={avgMastery} size={56} label="" />}
        </div>
      </div>

      {/* Curricula */}
      <section className="fade-up space-y-4" style={{ animationDelay: '120ms' }}>
        <h2 className="font-display text-xl text-stone-100">Your curricula</h2>
        <div className="grid gap-4 md:grid-cols-2">
          {stats.curricula.map((c) => (
            <div
              key={c.id}
              className="card group relative flex flex-col p-5 transition-all hover:-translate-y-0.5 hover:border-amber-400/25"
            >
              {/* The title link covers the whole card; the exam button sits above it. */}
              <Link to={`/curriculum/${c.id}`} className="font-display text-lg leading-snug text-stone-50 after:absolute after:inset-0">
                {c.title}
              </Link>
              <p className="mt-1 text-sm text-stone-500">
                {c.topic_count} topics · {c.studied_count} assessed
              </p>
              <div className="mt-5 flex items-center gap-3">
                <MasteryBar value={c.mastery} />
                <Link to={`/exam?curriculum=${c.id}`} className="btn btn-secondary btn-sm relative z-10 ml-auto">
                  Comprehensive exam
                </Link>
              </div>
            </div>
          ))}
          <Link
            to="/build"
            className="flex min-h-36 flex-col items-center justify-center rounded-2xl border border-dashed border-white/15 p-5 text-stone-400 transition-colors hover:border-amber-400/40 hover:bg-amber-400/[0.03] hover:text-amber-200"
          >
            <span className="text-2xl leading-none">+</span>
            <span className="mt-2 text-sm font-medium">New curriculum</span>
            {stats.curricula.length === 0 && (
              <span className="mt-1 text-xs text-stone-500">Just say what you want to learn.</span>
            )}
          </Link>
        </div>
      </section>

      <ClaudeConnector />
    </div>
  );
}

// The URL to add as a custom connector in the Claude app (see backend/app/connector.py).
function ClaudeConnector() {
  const [url, setUrl] = useState('');
  const [show, setShow] = useState(false);

  useEffect(() => {
    getConnector().then((c) => setUrl(backendOrigin() + c.path));
  }, []);

  return (
    <details className="card fade-up p-5 text-sm text-stone-400">
      <summary className="cursor-pointer font-display text-base text-stone-200">Use Polycognia from the Claude app</summary>
      <div className="mt-4 space-y-3">
        <p>
          In Claude, go to Settings → Connectors → Add custom connector and paste this URL. Then ask Claude
          to "examine me" and answer with dictation. Claude runs the exam, and your results are saved here.
        </p>
        <div className="flex items-center gap-2">
          <code className="flex-1 break-all rounded-lg bg-white/[0.04] px-3 py-2 text-stone-200">
            {show ? url : url.replace(/\/mcp\/.*/, '/mcp/••••••••')}
          </code>
          <button onClick={() => setShow(!show)} className="btn btn-ghost btn-sm">{show ? 'Hide' : 'Show'}</button>
          <button onClick={() => navigator.clipboard.writeText(url)} className="btn btn-secondary btn-sm">Copy</button>
        </div>
        <p className="text-stone-500">
          Keep this URL private: it works without a password. It only works once the backend is reachable from
          the internet (e.g. deployed), not while it runs only on localhost.
        </p>
      </div>
    </details>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div className="card p-5">
      <p className="eyebrow">{label}</p>
      <p className="mt-2 font-display text-4xl font-medium text-stone-50">{value}</p>
      <p className="mt-1 text-sm text-stone-500">{note}</p>
    </div>
  );
}
