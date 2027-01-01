import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { getLectureTopic, lectureChat, markStudied } from '../api';
import ChatWindow, { type Message } from '../components/ChatWindow';

export default function LecturePage() {
  const topicId = Number(useParams().topicId);
  const [title, setTitle] = useState('');
  const [messages, setMessages] = useState<Message[]>([]);
  const [sessionId, setSessionId] = useState<number | undefined>();
  const [loading, setLoading] = useState(false);
  const [studied, setStudied] = useState(false);

  useEffect(() => {
    getLectureTopic(topicId).then((t) => setTitle(t.title));
  }, [topicId]);

  const send = async (text: string) => {
    setMessages((prev) => [...prev, { role: 'user', content: text }]);
    setLoading(true);
    try {
      const res = await lectureChat(text, topicId, sessionId);
      setSessionId(res.session_id);
      setMessages((prev) => [...prev, { role: 'assistant', content: res.reply }]);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Something went wrong';
      setMessages((prev) => [...prev, { role: 'assistant', content: `Error: ${message}` }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6 flex flex-wrap items-end gap-3 border-b border-white/[0.06] pb-5">
        <div className="min-w-0 flex-1">
          <p className="eyebrow">Study session</p>
          <h1 className="mt-1 font-display text-2xl font-medium text-stone-50">{title || ' '}</h1>
        </div>
        <button
          onClick={() => markStudied(topicId).then(() => setStudied(true))}
          disabled={studied}
          title="Adds this topic to your review queue"
          className={`btn ${studied ? 'btn-secondary text-emerald-300 disabled:opacity-100' : 'btn-secondary'}`}
        >
          {studied ? '✓ Marked as studied' : 'Mark as studied'}
        </button>
        <Link to={`/exam?topic=${topicId}`} className="btn btn-primary">Exam me on this</Link>
      </div>
      <ChatWindow
        messages={messages}
        onSend={send}
        loading={loading}
        placeholder="Ask about this topic..."
        shortcuts={[
          { label: 'Teach me this topic', message: 'Teach me this topic from the beginning.' },
          { label: 'Examples & analogies', message: 'Give me concrete examples and analogies for this topic.' },
          { label: 'Summary', message: 'Give me a concise summary of the key ideas.' },
        ]}
      />
    </div>
  );
}
