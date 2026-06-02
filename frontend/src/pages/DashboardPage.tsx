import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getDashboard, getDueTopics, type DashboardStats, type DueTopic } from '../api';

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [due, setDue] = useState<DueTopic[]>([]);

  useEffect(() => {
    getDashboard().then(setStats);
    getDueTopics().then(setDue);
  }, []);

  if (!stats) return <div className="text-gray-500 mt-10">Loading...</div>;

  const urgencyColor = (u: string) => {
    if (u === 'overdue') return 'text-red-400';
    if (u === 'due') return 'text-yellow-400';
    return 'text-gray-500';
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold text-white mb-1">Dashboard</h1>
        <p className="text-gray-400">Your daily learning overview</p>
      </div>

      {/* Stats cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Curricula" value={stats.total_curricula} />
        <StatCard label="Topics" value={stats.total_topics} />
        <StatCard label="Studied" value={stats.topics_studied} />
        <StatCard label="Due for Review" value={stats.topics_due} highlight={stats.topics_due > 0} />
      </div>

      {/* Quick actions */}
      <div className="flex gap-3">
        <Link
          to="/build"
          className="px-4 py-2.5 bg-indigo-600 hover:bg-indigo-500 rounded-lg text-white text-sm font-medium transition-colors"
        >
          Build New Curriculum
        </Link>
        {stats.topics_due > 0 && (
          <Link
            to="/quiz"
            className="px-4 py-2.5 bg-emerald-600 hover:bg-emerald-500 rounded-lg text-white text-sm font-medium transition-colors"
          >
            Quiz Me ({stats.topics_due} due)
          </Link>
        )}
      </div>

      {/* Due topics */}
      {due.length > 0 && (
        <div>
          <h2 className="text-lg font-medium text-white mb-3">Review Queue</h2>
          <div className="bg-gray-900 border border-gray-800 rounded-xl divide-y divide-gray-800">
            {due.slice(0, 10).map((t) => (
              <div key={t.topic_id} className="flex items-center justify-between px-4 py-3">
                <div>
                  <span className="text-white">{t.topic_title}</span>
                  <span className="text-gray-600 text-sm ml-2">{t.curriculum_title}</span>
                </div>
                <div className="flex items-center gap-3">
                  <span className={`text-xs font-medium ${urgencyColor(t.urgency)}`}>
                    {t.urgency}
                  </span>
                  <MasteryBar score={t.mastery_score} />
                  <Link
                    to={`/quiz/${t.topic_id}`}
                    className="text-xs px-2.5 py-1 bg-gray-800 hover:bg-gray-700 rounded text-gray-300 transition-colors"
                  >
                    Quiz
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Curricula */}
      {stats.curricula.length > 0 && (
        <div>
          <h2 className="text-lg font-medium text-white mb-3">Your Curricula</h2>
          <div className="grid gap-3 md:grid-cols-2">
            {stats.curricula.map((c) => (
              <Link
                key={c.id}
                to={`/curriculum/${c.id}`}
                className="bg-gray-900 border border-gray-800 rounded-xl p-4 hover:border-gray-700 transition-colors text-left block"
              >
                <h3 className="text-white font-medium mb-1">{c.title}</h3>
                <div className="flex items-center gap-4 text-sm text-gray-400">
                  <span>{c.topic_count} topics</span>
                  <span>{c.studied_count} studied</span>
                  <MasteryBar score={c.mastery} />
                </div>
              </Link>
            ))}
          </div>
        </div>
      )}

      {stats.total_curricula === 0 && (
        <div className="text-center py-12 text-gray-500">
          <p className="text-lg mb-2">No curricula yet</p>
          <p>Start by building your first curriculum</p>
        </div>
      )}
    </div>
  );
}

function StatCard({ label, value, highlight }: { label: string; value: number; highlight?: boolean }) {
  return (
    <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
      <p className="text-gray-500 text-sm">{label}</p>
      <p className={`text-2xl font-semibold mt-1 ${highlight ? 'text-yellow-400' : 'text-white'}`}>
        {value}
      </p>
    </div>
  );
}

function MasteryBar({ score }: { score: number }) {
  const pct = Math.round(score * 100);
  const color = pct >= 70 ? 'bg-emerald-500' : pct >= 40 ? 'bg-yellow-500' : 'bg-red-500';
  return (
    <div className="flex items-center gap-1.5">
      <div className="w-16 h-1.5 bg-gray-700 rounded-full overflow-hidden">
        <div className={`h-full ${color} rounded-full`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs text-gray-500">{pct}%</span>
    </div>
  );
}
