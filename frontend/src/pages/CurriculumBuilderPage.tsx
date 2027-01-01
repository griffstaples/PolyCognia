import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { generateCurriculum } from '../api';

// One box: say what you want to learn, however roughly. You can refine the
// curriculum afterward from its page, so there's no need to get this perfect.

const examples = [
  'Computer networking, deep enough to pass a systems qualifying exam',
  'Linear algebra for machine learning',
  'The fall of the Roman Republic',
  'Organic chemistry from scratch',
];

export default function CurriculumBuilderPage() {
  const [goal, setGoal] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const navigate = useNavigate();

  const create = async () => {
    setLoading(true);
    setError('');
    try {
      const curriculum = await generateCurriculum(goal.trim());
      navigate(`/curriculum/${curriculum.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong');
      setLoading(false);
    }
  };

  return (
    <div className="fade-up mx-auto max-w-2xl pt-6">
      <p className="eyebrow">New curriculum</p>
      <h1 className="page-title mt-2">
        What do you want to <em className="text-amber-200">learn</em>?
      </h1>
      <p className="mt-3 text-stone-400">
        A few words is enough. Add your background or goals if you like. You can adjust the curriculum afterward.
      </p>

      <div className="mt-8 space-y-4">
        <textarea
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && (e.metaKey || e.ctrlKey) && goal.trim() && !loading && create()}
          placeholder="e.g. Computer networking, deep enough to pass a systems qualifying exam. I know basic programming."
          rows={5}
          autoFocus
          disabled={loading}
          className="field resize-y text-lg"
        />
        <div className="flex flex-wrap gap-2">
          {examples.map((ex) => (
            <button key={ex} onClick={() => setGoal(ex)} disabled={loading}
              className="chip px-3 py-1 text-xs transition-colors hover:border-amber-400/40 hover:text-amber-200">
              {ex}
            </button>
          ))}
        </div>
        {error && <p className="error">{error}</p>}
        <div className="flex items-center gap-4 pt-2">
          <button onClick={create} disabled={!goal.trim() || loading} className="btn btn-primary px-6 py-3">
            {loading ? <span className="loading">Designing your curriculum</span> : 'Create curriculum'}
          </button>
          <span className="text-sm text-stone-500">
            {loading ? 'This can take up to a minute.' : '⌘ Enter'}
          </span>
        </div>
      </div>
    </div>
  );
}
