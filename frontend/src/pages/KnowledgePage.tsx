import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getKnowledge, type Concept } from '../api';
import { ScoreRing } from '../components/Score';

// What Polycognia believes you know: one row per concept, most urgent first.

export default function KnowledgePage() {
  const [concepts, setConcepts] = useState<Concept[] | null>(null);

  useEffect(() => {
    getKnowledge().then(setConcepts);
  }, []);

  if (!concepts) return <p className="loading mt-10 text-stone-500">Loading</p>;

  // Same thresholds as the colour scale in Score.tsx.
  const strong = concepts.filter((c) => c.mastery >= 0.7).length;
  const weak = concepts.filter((c) => c.mastery < 0.4).length;
  const developing = concepts.length - strong - weak;
  const due = concepts.filter((c) => c.due).length;

  return (
    <div className="space-y-8">
      <div className="fade-up">
        <p className="eyebrow">Knowledge</p>
        <h1 className="page-title mt-2">What you know.</h1>
        <p className="mt-3 max-w-2xl text-stone-400">
          What your exams, homework and chat answers show you understand. Mastery fades over time until you review.
        </p>
      </div>

      {concepts.length === 0 ? (
        <div className="card fade-up p-10 text-center text-stone-500">
          <p className="font-display text-lg text-stone-300">Nothing yet</p>
          <p className="mt-1 text-sm">Study a topic or take an exam to start building your knowledge model.</p>
        </div>
      ) : (
        <div className="card fade-up p-5" style={{ animationDelay: '60ms' }}>
          {/* One stacked bar: how your concepts split between strong, developing and weak. */}
          <div className="flex h-2.5 gap-0.5 overflow-hidden rounded-full">
            {strong > 0 && <div className="bg-emerald-400" style={{ flex: strong }} />}
            {developing > 0 && <div className="bg-amber-400" style={{ flex: developing }} />}
            {weak > 0 && <div className="bg-rose-400" style={{ flex: weak }} />}
          </div>
          <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-sm">
            <Legend color="bg-emerald-400" label="Strong" count={strong} />
            <Legend color="bg-amber-400" label="Developing" count={developing} />
            <Legend color="bg-rose-400" label="Weak" count={weak} />
            {due > 0 && (
              <Link to="/exam" className="link ml-auto">Review {due} due →</Link>
            )}
          </div>
        </div>
      )}

      <div className="space-y-3">
        {concepts.map((c, i) => (
          <div key={c.node_id} className="card fade-up p-5" style={{ animationDelay: `${Math.min(i, 10) * 30 + 100}ms` }}>
            <div className="flex items-center gap-4">
              <ScoreRing value={c.mastery} size={46} />
              <div className="min-w-0 flex-1">
                <p className="font-medium text-stone-100">{c.name}</p>
                <p className="text-sm text-stone-500">{c.curriculum_title}</p>
              </div>
              {c.due ? (
                <span className="chip border-amber-400/30 bg-amber-400/10 text-amber-200">Due</span>
              ) : (
                <span className="hidden text-xs text-stone-500 sm:inline">Review {c.next_review}</span>
              )}
              {c.topic_id ? (
                <Link to={`/exam?topic=${c.topic_id}`} className="btn btn-secondary btn-sm">Exam</Link>
              ) : (
                // Concepts from the chat have no curriculum topic, so practice them there.
                <Link to={`/?ask=${encodeURIComponent(`Quiz me on ${c.name}.`)}`} className="btn btn-secondary btn-sm">
                  Practice
                </Link>
              )}
            </div>
            {(c.strengths.length > 0 || c.weak_points.length > 0) && (
              <div className="mt-4 grid gap-4 border-t border-white/[0.06] pt-4 text-sm md:grid-cols-2">
                <List title="Understands" items={c.strengths} mark="✓" color="text-emerald-400" />
                <List title="Gaps" items={c.weak_points} mark="→" color="text-amber-400" />
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

function Legend({ color, label, count }: { color: string; label: string; count: number }) {
  return (
    <span className="flex items-center gap-2 text-stone-400">
      <span className={`size-2 rounded-full ${color}`} />
      {label} <span className="font-medium tabular-nums text-stone-200">{count}</span>
    </span>
  );
}

function List({ title, items, mark, color }: { title: string; items: string[]; mark: string; color: string }) {
  if (items.length === 0) return null;
  return (
    <div>
      <p className={`eyebrow mb-2 ${color}`}>{title}</p>
      <ul className="space-y-1 text-stone-400">
        {items.map((item) => (
          <li key={item} className="flex gap-2"><span className={color}>{mark}</span>{item}</li>
        ))}
      </ul>
    </div>
  );
}
