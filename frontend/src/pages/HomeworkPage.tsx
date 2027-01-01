import { useEffect, useState } from 'react';
import { listHomework, submitHomework, type HomeworkProblem } from '../api';
import Markdown from '../components/Markdown';
import { scoreColor } from '../components/Score';

// Optional long-form problems created after exams. Answer whenever you like.

export default function HomeworkPage() {
  const [problems, setProblems] = useState<HomeworkProblem[] | null>(null);

  useEffect(() => {
    listHomework().then(setProblems);
  }, []);

  if (!problems) return <p className="loading mt-10 text-stone-500">Loading</p>;

  const replace = (updated: HomeworkProblem) =>
    setProblems((ps) => ps!.map((p) => (p.id === updated.id ? updated : p)));
  const open = problems.filter((p) => p.score === null);
  const done = problems.filter((p) => p.score !== null);

  return (
    <div className="mx-auto max-w-3xl space-y-10">
      <div className="fade-up">
        <p className="eyebrow">Homework</p>
        <h1 className="page-title mt-2">Take your time.</h1>
        <p className="mt-3 text-stone-400">Optional written problems from your exams. No time limit.</p>
      </div>

      {problems.length === 0 && (
        <div className="card fade-up p-10 text-center text-stone-500">
          <p className="font-display text-lg text-stone-300">No homework yet</p>
          <p className="mt-1 text-sm">You can create some at the end of any exam.</p>
        </div>
      )}

      {open.length > 0 && (
        <section className="fade-up space-y-3">
          <h2 className="flex items-center gap-2 font-display text-xl text-stone-100">
            To do <span className="chip">{open.length}</span>
          </h2>
          {open.map((p) => <Problem key={p.id} problem={p} onGraded={replace} />)}
        </section>
      )}

      {done.length > 0 && (
        <section className="fade-up space-y-3">
          <h2 className="flex items-center gap-2 font-display text-xl text-stone-100">
            Done <span className="chip">{done.length}</span>
          </h2>
          {done.map((p) => <Problem key={p.id} problem={p} onGraded={replace} />)}
        </section>
      )}
    </div>
  );
}

function Problem({ problem, onGraded }: { problem: HomeworkProblem; onGraded: (p: HomeworkProblem) => void }) {
  const [expanded, setExpanded] = useState(problem.score === null);
  const [answer, setAnswer] = useState(problem.user_answer);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const submit = async () => {
    setLoading(true);
    setError('');
    try {
      onGraded(await submitHomework(problem.id, answer));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className={`card transition-colors ${expanded ? 'border-white/[0.12]' : 'hover:border-white/[0.12]'}`}>
      <button onClick={() => setExpanded(!expanded)} className="flex w-full items-center gap-3 p-5 text-left">
        <span className="chip border-amber-400/20 bg-amber-400/10 capitalize text-amber-200">{problem.kind}</span>
        <span className="min-w-0 flex-1">
          <span className="block font-medium text-stone-100">{problem.title}</span>
          <span className="block text-sm text-stone-500">{problem.topic_title}</span>
        </span>
        {problem.score !== null && (
          <span className="font-display text-xl tabular-nums" style={{ color: scoreColor(problem.score / 10) }}>
            {problem.score}<span className="text-sm text-stone-500">/10</span>
          </span>
        )}
        <span className={`text-lg text-stone-500 transition-transform ${expanded ? 'rotate-90' : ''}`}>›</span>
      </button>

      {expanded && (
        <div className="fade-up space-y-5 border-t border-white/[0.06] p-5">
          <div className="text-stone-200"><Markdown>{problem.prompt}</Markdown></div>
          <textarea
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            placeholder="Write your answer (markdown is fine)..."
            rows={10}
            className="field resize-y font-mono text-sm leading-relaxed"
          />
          {error && <p className="error">{error}</p>}
          <button onClick={submit} disabled={!answer.trim() || loading} className="btn btn-primary">
            {loading ? <span className="loading">Grading</span> : problem.score === null ? 'Submit' : 'Resubmit'}
          </button>

          {problem.score !== null && (
            <div className="space-y-3">
              <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-5">
                <h3 className="mb-2 font-medium text-stone-100">Feedback</h3>
                <div className="text-stone-300"><Markdown>{problem.feedback}</Markdown></div>
              </div>
              <details className="group rounded-xl border border-emerald-400/15 bg-emerald-400/[0.04] p-5">
                <summary className="cursor-pointer list-none font-medium text-emerald-300">
                  <span className="mr-2 inline-block transition-transform group-open:rotate-90">›</span>
                  Model solution
                </summary>
                <div className="mt-3 text-stone-300"><Markdown>{problem.model_solution}</Markdown></div>
              </details>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
