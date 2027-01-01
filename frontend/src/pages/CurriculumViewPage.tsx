import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { deleteCurriculum, getCurriculum, getTopics, reviseCurriculum, type Curriculum, type Topic } from '../api';

export default function CurriculumViewPage() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const [curriculum, setCurriculum] = useState<Curriculum | null>(null);
  const [topics, setTopics] = useState<Topic[]>([]);
  const [instruction, setInstruction] = useState('');
  const [revising, setRevising] = useState(false);
  const [error, setError] = useState('');

  const load = () => {
    getCurriculum(id).then(setCurriculum);
    getTopics(id).then(setTopics);
  };
  useEffect(load, [id]);

  const revise = async () => {
    setRevising(true);
    setError('');
    try {
      await reviseCurriculum(id, instruction.trim());
      setInstruction('');
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong');
    } finally {
      setRevising(false);
    }
  };

  const remove = async () => {
    if (!confirm('Delete this curriculum? Your knowledge history is kept.')) return;
    await deleteCurriculum(id);
    navigate('/dashboard');
  };

  if (!curriculum) return <p className="loading mt-10 text-stone-500">Loading</p>;

  // Leaves are the topics you actually study; their hours add up to the whole.
  const leaves = topics.flatMap(function collect(t: Topic): Topic[] {
    return t.children.length ? t.children.flatMap(collect) : [t];
  });
  const hours = leaves.reduce((sum, t) => sum + (t.estimated_hours ?? 0), 0);

  return (
    <div className="space-y-8">
      <div className="fade-up">
        <Link to="/dashboard" className="link text-sm">← Dashboard</Link>
        <div className="mt-4 flex flex-wrap items-start gap-4">
          <div className="min-w-0 flex-1">
            <p className="eyebrow">Curriculum</p>
            <h1 className="page-title mt-2">{curriculum.title}</h1>
            {curriculum.description && <p className="mt-3 max-w-2xl text-stone-400">{curriculum.description}</p>}
            <div className="mt-4 flex flex-wrap gap-2">
              <span className="chip">{topics.length} sections</span>
              <span className="chip">{leaves.length} topics</span>
              {hours > 0 && <span className="chip">~{Math.round(hours)} hours</span>}
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button onClick={remove} className="btn btn-ghost hover:text-rose-300">Delete</button>
            <Link to={`/exam?curriculum=${id}`} className="btn btn-primary">Comprehensive exam</Link>
          </div>
        </div>
      </div>

      {/* Refine in plain language */}
      <div className="fade-up space-y-2" style={{ animationDelay: '60ms' }}>
        <div className="flex items-center gap-2 rounded-2xl border border-white/10 bg-stone-900/80 p-1.5 pl-4 transition-colors focus-within:border-amber-400/50">
          <span className="text-amber-300" aria-hidden="true">✦</span>
          <input
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && instruction.trim() && !revising && revise()}
            placeholder='Adjust it, e.g. "go deeper on routing", "drop the history", "add a section on QUIC"'
            disabled={revising}
            className="min-w-0 flex-1 bg-transparent py-2 text-stone-100 placeholder-stone-500 focus:outline-none disabled:opacity-60"
          />
          <button onClick={revise} disabled={!instruction.trim() || revising} className="btn btn-secondary">
            {revising ? <span className="loading">Updating</span> : 'Update'}
          </button>
        </div>
        {error && <p className="error">{error}</p>}
      </div>

      <div className={`space-y-3 transition-opacity ${revising ? 'opacity-50' : ''}`}>
        {topics.map((t, i) => (
          <div key={t.id} className="card fade-up p-2" style={{ animationDelay: `${100 + i * 40}ms` }}>
            <TopicNode topic={t} depth={0} number={i + 1} />
          </div>
        ))}
      </div>
    </div>
  );
}

const difficultyLabel = ['', 'Introductory', 'Beginner', 'Intermediate', 'Advanced', 'Expert'];

function TopicNode({ topic, depth, number }: { topic: Topic; depth: number; number?: number }) {
  const [expanded, setExpanded] = useState(depth < 1);
  const hasChildren = topic.children.length > 0;

  return (
    <div>
      <div className="group flex items-center gap-3 rounded-xl px-3 py-2 transition-colors hover:bg-white/[0.03]">
        <button onClick={() => setExpanded(!expanded)} className="flex min-w-0 flex-1 items-center gap-3 text-left">
          <span className="grid size-5 shrink-0 place-items-center text-stone-500 group-hover:text-stone-200">
            {hasChildren ? (
              <span className={`text-lg leading-none transition-transform ${expanded ? 'rotate-90' : ''}`}>›</span>
            ) : (
              <span className="size-1.5 rounded-full bg-stone-600" />
            )}
          </span>
          {number && (
            <span className="font-display text-sm tabular-nums text-amber-300/70">{String(number).padStart(2, '0')}</span>
          )}
          <span className={depth === 0 ? 'font-display text-lg text-stone-50' : 'text-stone-200'}>{topic.title}</span>
        </button>
        {topic.importance !== 'core' && <span className="chip hidden sm:inline-flex">{topic.importance}</span>}
        {topic.difficulty != null && <Difficulty level={topic.difficulty} />}
        <div className="flex gap-1.5 opacity-70 transition-opacity group-hover:opacity-100">
          <Link to={`/lecture/${topic.id}`} className="btn btn-secondary btn-sm">Study</Link>
          <Link to={`/exam?topic=${topic.id}`} className="btn btn-secondary btn-sm">Exam</Link>
        </div>
      </div>

      {expanded && (topic.description || (!hasChildren && topic.outcomes.length > 0)) && (
        <div className="mb-2 ml-11 mr-3 text-sm">
          {topic.description && <p className="leading-relaxed text-stone-500">{topic.description}</p>}
          {!hasChildren && topic.outcomes.length > 0 && (
            <ul className="mt-2 space-y-1 text-xs text-stone-500">
              {topic.outcomes.map((o) => (
                <li key={o} className="flex gap-2"><span className="text-amber-400/60">✓</span>{o}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {expanded && hasChildren && (
        <div className="mb-1 ml-5 border-l border-white/[0.07] pl-2">
          {topic.children.map((c) => <TopicNode key={c.id} topic={c} depth={depth + 1} />)}
        </div>
      )}
    </div>
  );
}

// Five little bars, filled up to the topic's difficulty.
function Difficulty({ level }: { level: number }) {
  return (
    <span className="hidden items-end gap-0.5 sm:flex" title={difficultyLabel[level]}>
      {[1, 2, 3, 4, 5].map((n) => (
        <span key={n} className={`w-1 rounded-sm ${n <= level ? 'bg-amber-300/70' : 'bg-white/10'}`} style={{ height: 4 + n * 2 }} />
      ))}
    </span>
  );
}
