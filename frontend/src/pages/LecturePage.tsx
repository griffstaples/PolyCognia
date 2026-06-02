import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { lectureChat, markStudied } from '../api';
import ChatWindow, { type Message } from '../components/ChatWindow';

export default function LecturePage() {
  const { topicId } = useParams<{ topicId: string }>();
  const navigate = useNavigate();
  const [messages, setMessages] = useState<Message[]>([]);
  const [sessionId, setSessionId] = useState<number | undefined>();
  const [loading, setLoading] = useState(false);
  const tid = Number(topicId);

  const handleSend = async (text: string) => {
    setMessages((prev) => [...prev, { role: 'user', content: text }]);
    setLoading(true);

    try {
      const res = await lectureChat(text, tid, sessionId);
      setSessionId(res.session_id);
      setMessages((prev) => [...prev, { role: 'assistant', content: res.reply }]);
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : 'Something went wrong';
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `Error: ${errMsg}` },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleMarkStudied = async () => {
    await markStudied(tid);
    navigate(-1);
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-xl font-semibold text-white">Lecture</h1>
        <button
          onClick={handleMarkStudied}
          className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 rounded-lg text-white text-sm transition-colors"
        >
          Mark as Studied
        </button>
      </div>
      <ChatWindow
        messages={messages}
        onSend={handleSend}
        loading={loading}
        placeholder="Ask about this topic..."
        shortcuts={[
          { label: 'Teach me this topic', message: 'Please teach me this topic from the beginning. Start with the fundamentals.' },
          { label: 'Give me examples', message: 'Can you give me practical examples and analogies for this topic?' },
          { label: 'Summary', message: 'Give me a concise summary of the key concepts.' },
        ]}
      />
    </div>
  );
}
