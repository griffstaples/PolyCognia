import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  answerQuestion, generateHomework, getExam, nextQuestion, startExam,
  type ExamSummary, type Grade, type HomeworkProblem, type Question,
} from '../api';
import AnswerBox from '../components/AnswerBox';
import Markdown from '../components/Markdown';
import { MasteryBar, ScoreRing, scoreColor } from '../components/Score';

// An oral exam. The URL decides the scope:
//   /exam?topic=5        one topic
//   /exam?curriculum=2   comprehensive exam across a curriculum
//   /exam                review whatever is due
//
// For each question: the examiner asks, you answer (speak or type), the examiner
// may ask follow-ups, then grades the whole exchange.

type Turn = { role: 'examiner' | 'student'; text: string };

export default function ExamPage() {
  const [params] = useSearchParams();
  const topicId = params.get('topic') ? Number(params.get('topic')) : undefined;
  const curriculumId = params.get('curriculum') ? Number(params.get('curriculum')) : undefined;

  const [sessionId, setSessionId] = useState<number | null>(null);
  const [title, setTitle] = useState('');
  const [question, setQuestion] = useState<Question | null>(null);
  const [questionNumber, setQuestionNumber] = useState(0);
  const [turns, setTurns] = useState<Turn[]>([]); // the exchange for the current question
  const [answer, setAnswer] = useState('');
  const [grade, setGrade] = useState<Grade | null>(null);
  const [summary, setSummary] = useState<ExamSummary | null>(null);
  const [homework, setHomework] = useState<HomeworkProblem[] | null>(null);
  const [loading, setLoading] = useState('');
  const [error, setError] = useState('');

  // Runs an API call with a loading message and error handling.
  const run = async (message: string, fn: () => Promise<void>) => {
    setLoading(message);
    setError('');
    try {
      await fn();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong');
    } finally {
      setLoading('');
    }
  };

  const showQuestion = (q: Question) => {
    setQuestion(q);
    setQuestionNumber((n) => n + 1);
    setTurns([{ role: 'examiner', text: q.question }]);
    setAnswer('');
    setGrade(null);
  };

  const begin = () => run('Preparing your first question', async () => {
    const res = await startExam({ topic_id: topicId, curriculum_id: curriculumId });
    setSessionId(res.session_id);
    setTitle(res.title);
    showQuestion(res.question);
  });

  const submit = (moveOn: boolean) => run('The examiner is considering your answer', async () => {
    const text = answer.trim() || "I don't know.";
    setTurns((t) => [...t, { role: 'student', text }]);
    setAnswer('');
    let res;
    try {
      res = await answerQuestion(sessionId!, text, moveOn);
    } catch (err) {
      // Put the answer back so it isn't lost.
      setTurns((t) => t.slice(0, -1));
      setAnswer(text);
      throw err;
    }
    if (res.follow_up) setTurns((t) => [...t, { role: 'examiner', text: res.follow_up! }]);
    if (res.grade) setGrade(res.grade);
  });

  const next = () => run('Preparing the next question', async () => {
    try {
      showQuestion(await nextQuestion(sessionId!));
    } catch (err) {
      // "Nothing is due" means the review is complete.
      if (err instanceof Error && err.message.includes('caught up')) await finish();
      else throw err;
    }
  });

  const finish = async () => {
    setSummary(await getExam(sessionId!));
  };

  const makeHomework = () => run('Writing homework problems', async () => {
    setHomework(await generateHomework(sessionId!));
  });

  const speak = (text: string) => {
    speechSynthesis.cancel();
    speechSynthesis.speak(new SpeechSynthesisUtterance(text));
  };

  // ── Before starting ──
  if (!sessionId) {
    const scope = topicId
      ? 'Questions on one topic.'
      : curriculumId
        ? 'A comprehensive exam across the whole curriculum.'
        : 'A review of the concepts that are due.';
    return (
      <div className="fade-up mx-auto max-w-2xl pt-6 text-center">
        <p className="eyebrow">Oral exam</p>
        <h1 className="page-title mt-3">
          The examiner will <em className="text-amber-200">see you now</em>.
        </h1>
        <p className="mt-4 text-stone-400">{scope}</p>

        <div className="mt-10 grid gap-3 text-left sm:grid-cols-3">
          <Step n={1} title="Listen">Open-ended questions, never multiple choice. Tap 🔊 to hear them.</Step>
          <Step n={2} title="Answer aloud">Record or type, as if in front of an examiner. Explaining clearly counts.</Step>
          <Step n={3} title="Get graded">Accuracy, depth and clarity, plus a model answer and your gaps.</Step>
        </div>

        {error && <p className="error mt-6">{error}</p>}
        <button onClick={begin} disabled={!!loading} className="btn btn-primary mt-10 px-8 py-3.5 text-base">
          {loading ? <span className="loading">{loading}</span> : 'Begin exam'}
        </button>
      </div>
    );
  }

  // ── After finishing ──
  if (summary) {
    const avg = summary.results.length
      ? summary.results.reduce((s, r) => s + (r.accuracy + r.depth + r.clarity) / 3, 0) / summary.results.length
      : 0;
    return (
      <div className="fade-up mx-auto max-w-2xl space-y-6">
        <div className="card flex items-center gap-6 p-6">
          {summary.results.length > 0 && <ScoreRing value={avg / 10} label={avg.toFixed(1)} size={88} />}
          <div>
            <p className="eyebrow">Results</p>
            <h1 className="mt-1 font-display text-2xl font-medium text-stone-50">{summary.title}</h1>
            <p className="mt-1 text-sm text-stone-400">
              {summary.results.length === 0
                ? 'No questions were graded.'
                : `${summary.results.length} question${summary.results.length === 1 ? '' : 's'} graded · average out of 10`}
            </p>
          </div>
        </div>

        {summary.results.length > 0 && (
          <div className="card divide-y divide-white/[0.06]">
            {summary.results.map((r, i) => (
              <div key={i} className="p-5">
                <p className="eyebrow">{r.topic_title}</p>
                <p className="mt-1.5 text-stone-200">{r.question}</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <ScorePill label="Accuracy" score={r.accuracy} />
                  <ScorePill label="Depth" score={r.depth} />
                  <ScorePill label="Clarity" score={r.clarity} />
                </div>
              </div>
            ))}
          </div>
        )}

        {summary.results.length > 0 && !homework && (
          <div className="card space-y-4 p-6">
            <div>
              <h2 className="font-display text-lg text-stone-50">Want some homework?</h2>
              <p className="mt-1 text-stone-400">
                Optional, longer written problems (calculations, derivations, essays) based on this exam, to do on
                your own time.
              </p>
            </div>
            {error && <p className="error">{error}</p>}
            <button onClick={makeHomework} disabled={!!loading} className="btn btn-primary">
              {loading ? <span className="loading">{loading}</span> : 'Create homework'}
            </button>
          </div>
        )}
        {homework && (
          <div className="fade-up rounded-2xl border border-emerald-400/20 bg-emerald-400/[0.06] p-6">
            <p className="font-medium text-emerald-300">✓ Homework created</p>
            <ul className="mt-3 space-y-1 text-stone-300">
              {homework.map((p) => <li key={p.id}>· {p.title}</li>)}
            </ul>
            <Link to="/homework" className="link mt-4 inline-block">Go to homework →</Link>
          </div>
        )}
        <Link to="/dashboard" className="link inline-block text-sm">← Dashboard</Link>
      </div>
    );
  }

  // ── During the exam ──
  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="flex items-end justify-between gap-4 border-b border-white/[0.06] pb-5">
        <div className="min-w-0">
          <p className="eyebrow">
            Question {questionNumber} · <span className="text-amber-300/80">{question?.topic_title}</span>
          </p>
          <h1 className="mt-1 truncate font-display text-2xl font-medium text-stone-50">{title}</h1>
        </div>
        <button onClick={() => run('', finish)} className="btn btn-ghost">Finish exam</button>
      </div>

      {/* The exchange so far */}
      <div className="space-y-4">
        {turns.map((turn, i) =>
          turn.role === 'examiner' ? (
            <div key={i} className="card fade-up relative overflow-hidden p-6">
              <div className="absolute inset-y-0 left-0 w-1 bg-gradient-to-b from-amber-300 to-amber-500/40" />
              <div className="flex items-center justify-between">
                <p className="eyebrow text-amber-300/80">{i === 0 ? 'Examiner' : 'Follow-up'}</p>
                <button onClick={() => speak(turn.text)} title="Read aloud"
                  className="btn btn-ghost btn-sm -mr-2 text-base">🔊</button>
              </div>
              <div className="mt-2 font-display text-[1.2rem] text-stone-50">
                <Markdown>{turn.text}</Markdown>
              </div>
            </div>
          ) : (
            <div key={i} className="fade-up ml-10 rounded-2xl rounded-tr-md border border-amber-400/15 bg-amber-400/[0.07] p-5">
              <p className="eyebrow">You</p>
              <p className="mt-1.5 whitespace-pre-wrap text-stone-200">{turn.text}</p>
            </div>
          ),
        )}
      </div>

      {error && <p className="error">{error}</p>}
      {loading && (
        <div className="flex items-center gap-3 text-sm text-stone-400">
          <span className="thinking"><i /><i /><i /></span>
          {loading}
        </div>
      )}

      {/* Answering */}
      {!grade && !loading && (
        <div className="fade-up space-y-3">
          <AnswerBox value={answer} onChange={setAnswer} hint={question?.topic_title ?? ''} />
          <div className="flex gap-3">
            <button onClick={() => submit(false)} disabled={!answer.trim()} className="btn btn-primary flex-1 py-3 text-base">
              Submit answer
            </button>
            <button onClick={() => submit(true)} title="Grade this question now, without more follow-ups"
              className="btn btn-secondary py-3">
              {answer.trim() ? 'Submit & move on' : "I don't know"}
            </button>
          </div>
        </div>
      )}

      {/* Grade */}
      {grade && (
        <div className="space-y-4">
          <div className="card fade-up grid grid-cols-3 divide-x divide-white/[0.06] py-5">
            <Score label="Accuracy" score={grade.accuracy} />
            <Score label="Depth" score={grade.depth} />
            <Score label="Clarity" score={grade.clarity} />
          </div>
          <Panel title="Feedback" accent="#d6d3d1" delay={80}><Markdown>{grade.feedback}</Markdown></Panel>
          <Panel title="A strong answer" accent="#34d399" delay={160}><Markdown>{grade.model_answer}</Markdown></Panel>
          {grade.weak_points.length > 0 && (
            <Panel title="Gaps to work on" accent="#fbbf24" delay={240}>
              <ul className="space-y-1.5 text-stone-300">
                {grade.weak_points.map((w) => <li key={w} className="flex gap-2"><span className="text-amber-400">→</span>{w}</li>)}
              </ul>
            </Panel>
          )}
          <div className="fade-up flex items-center justify-center gap-3 text-sm text-stone-500" style={{ animationDelay: '300ms' }}>
            <span>Mastery</span>
            <MasteryBar value={grade.mastery} />
            <span>· next review {grade.next_review}</span>
          </div>
          <div className="flex gap-3">
            <button onClick={next} className="btn btn-primary flex-1 py-3 text-base">Next question →</button>
            <button onClick={() => run('', finish)} className="btn btn-secondary px-6 py-3">Finish</button>
          </div>
        </div>
      )}
    </div>
  );
}

function Step({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <div className="card p-5">
      <span className="grid size-7 place-items-center rounded-full bg-amber-400/15 font-display text-sm text-amber-200">{n}</span>
      <p className="mt-3 font-medium text-stone-100">{title}</p>
      <p className="mt-1 text-sm leading-relaxed text-stone-500">{children}</p>
    </div>
  );
}

function Score({ label, score }: { label: string; score: number }) {
  return (
    <div className="flex flex-col items-center gap-2">
      <ScoreRing value={score / 10} label={String(score)} size={64} />
      <p className="text-sm text-stone-400">{label}</p>
    </div>
  );
}

function ScorePill({ label, score }: { label: string; score: number }) {
  return (
    <span className="chip gap-1.5">
      {label}
      <span className="font-semibold tabular-nums" style={{ color: scoreColor(score / 10) }}>{score}</span>
    </span>
  );
}

function Panel({ title, accent, delay, children }: { title: string; accent: string; delay: number; children: React.ReactNode }) {
  return (
    <div className="card fade-up p-6" style={{ animationDelay: `${delay}ms` }}>
      <h3 className="mb-3 flex items-center gap-2 font-medium text-stone-100">
        <span className="size-2 rounded-full" style={{ background: accent }} />
        {title}
      </h3>
      {children}
    </div>
  );
}
