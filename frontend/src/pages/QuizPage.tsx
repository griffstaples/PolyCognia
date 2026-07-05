import { useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { startQuiz, submitAnswer, nextQuestion, type QuizStartResponse, type QuizAnswerResponse } from '../api';

type Phase = 'start' | 'question' | 'result';

export default function QuizPage() {
  const { topicId } = useParams<{ topicId: string }>();
  const [phase, setPhase] = useState<Phase>('start');
  const [quiz, setQuiz] = useState<QuizStartResponse | null>(null);
  const [answer, setAnswer] = useState('');
  const [result, setResult] = useState<QuizAnswerResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleStart = async () => {
    setLoading(true);
    setError('');
    try {
      const q = await startQuiz(topicId ? Number(topicId) : undefined);
      setQuiz(q);
      setPhase('question');
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to start quiz');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async () => {
    if (!quiz || !answer.trim()) return;
    setLoading(true);
    try {
      const res = await submitAnswer(quiz.session_id, answer.trim());
      setResult(res);
      setPhase('result');
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to submit answer');
    } finally {
      setLoading(false);
    }
  };

  const handleNext = async () => {
    if (!quiz) return;
    setLoading(true);
    setAnswer('');
    setResult(null);
    setError('');
    try {
      const next = await nextQuestion(quiz.session_id);
      setQuiz({ ...quiz, question: next.question, question_type: next.question_type });
      setPhase('question');
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to get next question');
    } finally {
      setLoading(false);
    }
  };

  const scoreColor = (score: number) => {
    if (score >= 8) return 'text-emerald-400';
    if (score >= 5) return 'text-yellow-400';
    return 'text-red-400';
  };

  return (
    <div className="max-w-2xl mx-auto">
      <h1 className="text-xl font-semibold text-white mb-6">Quiz</h1>

      {phase === 'start' && (
        <div className="text-center py-16">
          <p className="text-gray-400 mb-6">
            {topicId ? 'Ready to test your knowledge?' : 'Quiz on your most due topics'}
          </p>
          {error && <p className="text-red-400 mb-4">{error}</p>}
          <button
            onClick={handleStart}
            disabled={loading}
            className="px-6 py-3 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 rounded-xl text-white font-medium text-lg transition-colors"
          >
            {loading ? 'Loading...' : 'Start Quiz'}
          </button>
        </div>
      )}

      {phase === 'question' && quiz && (
        <div className="space-y-6">
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-6">
            <div className="flex items-center gap-2 mb-4">
              <span className="text-xs px-2 py-0.5 bg-gray-800 rounded text-gray-400">
                {quiz.question_type}
              </span>
              <span className="text-sm text-gray-500">{quiz.topic_title}</span>
            </div>
            <p className="text-white text-lg">{quiz.question}</p>
          </div>

          <textarea
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            placeholder="Type your answer..."
            rows={6}
            className="w-full bg-gray-800 border border-gray-700 rounded-xl px-4 py-3 text-white placeholder-gray-500 focus:outline-none focus:border-indigo-500 resize-none"
          />

          {error && <p className="text-red-400">{error}</p>}

          <button
            onClick={handleSubmit}
            disabled={!answer.trim() || loading}
            className="w-full py-3 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 rounded-xl text-white font-medium transition-colors"
          >
            {loading ? 'Evaluating...' : 'Submit Answer'}
          </button>
        </div>
      )}

      {phase === 'result' && result && (
        <div className="space-y-6">
          {/* Scores */}
          <div className="grid grid-cols-3 gap-4">
            <ScoreCard label="Accuracy" score={result.accuracy} />
            <ScoreCard label="Concision" score={result.concision} />
            <ScoreCard label="Completeness" score={result.completeness} />
          </div>

          {/* Mastery update */}
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-4 flex items-center justify-between">
            <span className="text-gray-400">Mastery Score</span>
            <span className={`text-lg font-medium ${scoreColor(result.mastery_score * 10)}`}>
              {Math.round(result.mastery_score * 100)}%
            </span>
          </div>

          {/* Feedback */}
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-6">
            <h3 className="text-white font-medium mb-2">Feedback</h3>
            <p className="text-gray-300 whitespace-pre-wrap">{result.feedback}</p>
          </div>

          {/* Correct answer */}
          {result.correct_answer && (
            <div className="bg-gray-900 border border-emerald-900/50 rounded-xl p-6">
              <h3 className="text-emerald-400 font-medium mb-2">Model Answer</h3>
              <p className="text-gray-300 whitespace-pre-wrap">{result.correct_answer}</p>
            </div>
          )}

          {/* Weak points */}
          {result.weak_points.length > 0 && (
            <div className="bg-gray-900 border border-yellow-900/50 rounded-xl p-4">
              <h3 className="text-yellow-400 font-medium mb-2">Areas to Improve</h3>
              <ul className="list-disc list-inside text-gray-400 space-y-1">
                {result.weak_points.map((wp, i) => (
                  <li key={i}>{wp}</li>
                ))}
              </ul>
            </div>
          )}

          <p className="text-gray-500 text-sm text-center">
            Next review: {result.next_review_in}
          </p>

          <div className="flex gap-3">
            <button
              onClick={handleNext}
              className="flex-1 py-3 bg-indigo-600 hover:bg-indigo-500 rounded-xl text-white font-medium transition-colors"
            >
              Next Question
            </button>
            <Link
              to="/"
              className="px-6 py-3 bg-gray-800 hover:bg-gray-700 rounded-xl text-gray-300 font-medium transition-colors text-center"
            >
              Done
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}

function ScoreCard({ label, score }: { label: string; score: number }) {
  const color = score >= 8 ? 'text-emerald-400' : score >= 5 ? 'text-yellow-400' : 'text-red-400';
  return (
    <div className="bg-gray-900 border border-gray-800 rounded-xl p-4 text-center">
      <p className="text-gray-500 text-sm">{label}</p>
      <p className={`text-2xl font-semibold mt-1 ${color}`}>{score}/10</p>
    </div>
  );
}
