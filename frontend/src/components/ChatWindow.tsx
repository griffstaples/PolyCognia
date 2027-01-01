import { useState, useRef, useEffect } from 'react';
import Markdown from './Markdown';
import Logo from './Logo';
import MicButton from './MicButton';
import { scoreColor } from './Score';
import type { SavedGrade } from '../api';

export interface Message {
  role: 'user' | 'assistant';
  content: string;
  saved?: SavedGrade[]; // free play: grades saved to the knowledge model with this reply
}

interface ChatWindowProps {
  messages: Message[];
  onSend: (message: string) => void;
  loading?: boolean;
  placeholder?: string;
  shortcuts?: { label: string; message: string }[];
  dictationHint?: string; // set to show a microphone button (the hint helps transcription)
  emptyTitle?: string;
  emptyText?: string;
}

export default function ChatWindow({
  messages, onSend, loading, placeholder, shortcuts, dictationHint, emptyTitle, emptyText,
}: ChatWindowProps) {
  const [input, setInput] = useState('');
  const [micBusy, setMicBusy] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;
    onSend(input.trim());
    setInput('');
  };

  return (
    <div className="flex h-[calc(100dvh-16rem)] min-h-96 flex-col">
      {/* Messages */}
      <div className="flex-1 space-y-6 overflow-y-auto pb-6 pr-1">
        {messages.length === 0 && !loading && (
          <div className="fade-up mx-auto mt-16 max-w-xl text-center">
            <Logo className="mx-auto size-12 drop-shadow-[0_0_24px_rgba(251,191,36,0.35)]" />
            <p className="mt-5 font-display text-2xl text-stone-100">{emptyTitle || 'Where shall we start?'}</p>
            <p className="mt-1 text-sm text-stone-500">{emptyText || 'Ask anything, or pick a way in.'}</p>
            {shortcuts && shortcuts.length > 0 && (
              <div className="mt-8 grid gap-3 sm:grid-cols-3">
                {shortcuts.map((s) => (
                  <button
                    key={s.label}
                    onClick={() => onSend(s.message)}
                    className="card p-4 text-left transition-all hover:-translate-y-0.5 hover:border-amber-400/30"
                  >
                    <span className="block text-sm font-medium text-stone-100">{s.label}</span>
                    <span className="mt-1 block text-xs leading-relaxed text-stone-500">{s.message}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {messages.map((msg, i) =>
          msg.role === 'assistant' ? (
            <div key={i} className="fade-up flex gap-3">
              <Logo className="mt-0.5 size-7 shrink-0" />
              <div className="min-w-0 flex-1">
                <Markdown>{msg.content}</Markdown>
                {msg.saved?.map((g, j) => (
                  <p key={j} className="mt-3 flex flex-wrap items-center gap-x-2 text-xs text-stone-500">
                    <span className="chip">Saved</span>
                    <span className="text-stone-300">{g.concept}</span>
                    <span style={{ color: scoreColor(g.score / 10) }}>{g.score}/10</span>
                    · mastery {Math.round(g.mastery * 100)}% · review {g.next_review}
                  </p>
                ))}
              </div>
            </div>
          ) : (
            <div key={i} className="fade-up flex justify-end">
              <p className="max-w-[80%] whitespace-pre-wrap rounded-2xl rounded-br-md border border-amber-400/15 bg-amber-400/10 px-4 py-2.5 text-stone-100">
                {msg.content}
              </p>
            </div>
          ),
        )}

        {loading && (
          <div className="flex items-center gap-3">
            <Logo className="size-7 shrink-0" />
            <span className="thinking"><i /><i /><i /></span>
          </div>
        )}
        <div ref={endRef} />
      </div>

      {/* Composer */}
      <form
        onSubmit={handleSubmit}
        className="flex items-end gap-2 rounded-2xl border border-white/10 bg-stone-900/80 p-2 shadow-xl shadow-black/30 transition-colors focus-within:border-amber-400/50"
      >
        <textarea
          value={input}
          onChange={(e) => {
            setInput(e.target.value);
            e.target.style.height = 'auto';
            e.target.style.height = Math.min(e.target.scrollHeight, 160) + 'px';
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              handleSubmit(e);
            }
          }}
          placeholder={placeholder || 'Type a message...'}
          disabled={loading || micBusy}
          rows={1}
          className="flex-1 resize-none bg-transparent px-3 py-2 text-stone-100 placeholder-stone-500 focus:outline-none disabled:opacity-50"
        />
        {dictationHint !== undefined && (
          <MicButton
            label="Dictate"
            hint={dictationHint}
            disabled={loading}
            onBusyChange={setMicBusy}
            onText={(text) => setInput(input ? `${input} ${text}` : text)}
          />
        )}
        <button type="submit" disabled={!input.trim() || loading || micBusy} className="btn btn-primary">
          Send
        </button>
      </form>
    </div>
  );
}
