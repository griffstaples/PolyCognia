import { useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { getFreePlay, listFreePlay, sendFreePlay } from '../api';
import ChatWindow, { type Message } from '../components/ChatWindow';

// The home screen: a chat with Polycognia ("free play" in the backend). Ask what to
// study or how you're doing, get taught, or get quizzed one question at a time.
// Every answer it grades is saved to your knowledge model (shown under the reply).
//
// URL: /?session=12 reopens a conversation; /?ask=... starts one with that message.

export default function ChatPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const urlSession = params.get('session') ? Number(params.get('session')) : undefined;

  const [sessionId, setSessionId] = useState<number | undefined>(urlSession);
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [past, setPast] = useState<{ id: number; title: string }[]>([]);
  const askedFromUrl = useRef(false);

  useEffect(() => {
    listFreePlay().then(setPast);
  }, [sessionId]);

  // Reopen the conversation named in the URL (on first load).
  useEffect(() => {
    if (urlSession) getFreePlay(urlSession).then((c) => setMessages(c.messages));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const open = (id: number | undefined) => {
    setSessionId(id);
    setMessages([]);
    navigate(id ? `/?session=${id}` : '/', { replace: true });
    if (id) getFreePlay(id).then((c) => setMessages(c.messages));
  };

  const send = async (text: string) => {
    setMessages((prev) => [...prev, { role: 'user', content: text }]);
    setLoading(true);
    try {
      const res = await sendFreePlay(text, sessionId);
      setMessages((prev) => [...prev, res.reply]);
      if (!sessionId) {
        setSessionId(res.session_id);
        navigate(`/?session=${res.session_id}`, { replace: true });
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Something went wrong';
      setMessages((prev) => [...prev, { role: 'assistant', content: `Error: ${message}` }]);
    } finally {
      setLoading(false);
    }
  };

  // "Practice" links on the Knowledge page arrive with ?ask=... (sent once).
  const ask = params.get('ask');
  useEffect(() => {
    if (ask && !askedFromUrl.current) {
      askedFromUrl.current = true;
      send(ask);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ask]);

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6 flex flex-wrap items-end gap-3 border-b border-white/[0.06] pb-5">
        <div className="min-w-0 flex-1">
          <p className="eyebrow">Chat</p>
          <h1 className="mt-1 font-display text-2xl font-medium text-stone-50">Talk to Polycognia</h1>
        </div>
        {past.length > 0 && (
          <select
            value={sessionId ?? ''}
            onChange={(e) => open(e.target.value ? Number(e.target.value) : undefined)}
            className="field max-w-60 py-1.5 text-sm"
          >
            <option value="">Past conversations</option>
            {past.map((s) => <option key={s.id} value={s.id}>{s.title}</option>)}
          </select>
        )}
        {sessionId && (
          <button onClick={() => open(undefined)} className="btn btn-secondary">New conversation</button>
        )}
      </div>
      <ChatWindow
        messages={messages}
        onSend={send}
        loading={loading}
        // The tutor's last question helps the transcriber with technical words.
        dictationHint={messages.findLast((m) => m.role === 'assistant')?.content.slice(0, 500) ?? ''}
        placeholder="Ask anything, or answer the question..."
        emptyTitle="What do you want to work on?"
        emptyText="Ask what to study or how you're doing, learn something new, or get quizzed. Every answer updates your knowledge model."
        shortcuts={[
          { label: 'What needs work?', message: 'What should I work on next, and why?' },
          { label: 'Quiz me', message: "Quiz me on what's due for review and what I know least well." },
          { label: 'Mock interview', message: "Run a mock technical interview on what I've been studying." },
        ]}
      />
    </div>
  );
}
