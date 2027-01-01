import { useEffect, useRef, useState } from 'react';
import { getProfile, saveProfile } from '../api';
import MicButton from '../components/MicButton';

// Free text about you. The backend adds it to every prompt (llm.with_about_me), so
// curricula, lessons, exam questions and feedback all fit your background and goals.

const MAX = 4000; // same limit as the backend

// Clicking one of these starts a new paragraph with that heading, as a nudge for what to write.
const starters = ['Background', 'What I already know', 'Goals', 'How I like to learn', 'Interests (for examples)'];

export default function ProfilePage() {
  const [saved, setSaved] = useState<string | null>(null); // what the server has
  const [text, setText] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const box = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    getProfile().then((p) => { setSaved(p.about_me); setText(p.about_me); });
  }, []);

  if (saved === null) return <p className="loading mt-10 text-stone-500">Loading</p>;

  const dirty = text.trim() !== saved;

  const save = async () => {
    setSaving(true);
    setError('');
    try {
      const p = await saveProfile(text);
      setSaved(p.about_me);
      setText(p.about_me);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save');
    } finally {
      setSaving(false);
    }
  };

  const addStarter = (heading: string) => {
    setText((t) => `${t.trim() ? t.trimEnd() + '\n\n' : ''}${heading}: `);
    box.current?.focus();
  };

  return (
    <div className="space-y-8">
      <div className="fade-up">
        <p className="eyebrow">Profile</p>
        <h1 className="page-title mt-2">About you.</h1>
        <p className="mt-3 max-w-2xl text-stone-400">
          Tell Polycognia who you are. It reads this before every curriculum, lesson, exam question and piece of
          feedback, so they fit your background and goals.
        </p>
      </div>

      <div className="fade-up grid gap-6 md:grid-cols-[1fr_17rem]" style={{ animationDelay: '60ms' }}>
        <div className="space-y-4">
          <div className="rounded-2xl border border-white/10 bg-stone-900/80 transition-colors focus-within:border-amber-400/50">
            <textarea
              ref={box}
              value={text}
              onChange={(e) => setText(e.target.value.slice(0, MAX))}
              onKeyDown={(e) => e.key === 's' && (e.metaKey || e.ctrlKey) && (e.preventDefault(), dirty && !saving && save())}
              placeholder={
                "e.g. I'm a robotics master's student. Comfortable with Python, linear algebra and basic control theory, " +
                "rusty on probability. Preparing for industry interviews in the spring. I learn best from concrete " +
                'examples and like analogies from cycling and cooking.'
              }
              rows={14}
              className="block w-full resize-y bg-transparent px-5 pt-4 pb-2 leading-relaxed text-stone-100 placeholder-stone-500 focus:outline-none"
            />
            <div className="flex items-center gap-3 border-t border-white/[0.06] px-3 py-2.5">
              <MicButton
                label="Dictate"
                hint="A learner describing their background and goals"
                onText={(t) => setText((cur) => (cur.trim() ? `${cur.trimEnd()} ${t}` : t).slice(0, MAX))}
              />
              <span className={`ml-auto text-xs tabular-nums ${text.length > MAX * 0.9 ? 'text-amber-300' : 'text-stone-500'}`}>
                {text.length} / {MAX}
              </span>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            {starters.map((s) => (
              <button key={s} onClick={() => addStarter(s)}
                className="chip px-3 py-1 text-xs transition-colors hover:border-amber-400/40 hover:text-amber-200">
                + {s}
              </button>
            ))}
          </div>

          {error && <p className="error">{error}</p>}
          <div className="flex items-center gap-4">
            <button onClick={save} disabled={!dirty || saving} className="btn btn-primary px-6">
              {saving ? <span className="loading">Saving</span> : 'Save profile'}
            </button>
            <span className="text-sm text-stone-500">
              {dirty ? 'Unsaved changes' : saved ? '✓ Saved' : ''}
            </span>
          </div>
        </div>

        <aside className="card h-fit space-y-4 p-5 text-sm">
          <h2 className="font-display text-lg text-stone-100">How it's used</h2>
          <ul className="space-y-2.5 text-stone-400">
            <li className="flex gap-2"><span className="text-amber-400">→</span>Curricula start at your level and aim at your goals.</li>
            <li className="flex gap-2"><span className="text-amber-400">→</span>Lessons use examples from your world.</li>
            <li className="flex gap-2"><span className="text-amber-400">→</span>Exam questions fit what you're preparing for.</li>
            <li className="flex gap-2"><span className="text-emerald-400">✓</span>Grading stays honest: your profile never makes it easier or harsher.</li>
          </ul>
          <p className="border-t border-white/[0.06] pt-4 text-xs leading-relaxed text-stone-500">
            Saved in your Polycognia database and sent with each request to OpenAI, or to Claude if you use the
            Claude connector.
          </p>
        </aside>
      </div>
    </div>
  );
}
