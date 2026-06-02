import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { curriculumChat } from '../api';
import ChatWindow, { type Message } from '../components/ChatWindow';

export default function CurriculumBuilderPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [sessionId, setSessionId] = useState<number | undefined>();
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const handleSend = async (text: string) => {
    setMessages((prev) => [...prev, { role: 'user', content: text }]);
    setLoading(true);

    try {
      const res = await curriculumChat(text, sessionId);
      setSessionId(res.session_id);
      setMessages((prev) => [...prev, { role: 'assistant', content: res.reply }]);

      if (res.curriculum_created && res.curriculum_id) {
        // Slight delay so user can read the response
        setTimeout(() => {
          navigate(`/curriculum/${res.curriculum_id}`);
        }, 2000);
      }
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

  const shortcuts = [
    { label: 'Learn a programming language', message: 'I want to learn a new programming language. Help me pick one and build a curriculum.' },
    { label: 'Study mathematics', message: 'I want to study mathematics. Let\'s discuss what area and build a curriculum.' },
    { label: 'History topic', message: 'I want to learn about a historical topic in depth. Help me plan it out.' },
    { label: 'Science subject', message: 'I want to study a science subject. Help me build a structured curriculum.' },
  ];

  return (
    <div>
      <h1 className="text-xl font-semibold text-white mb-4">Build a Curriculum</h1>
      <ChatWindow
        messages={messages}
        onSend={handleSend}
        loading={loading}
        placeholder="Describe what you want to learn..."
        shortcuts={shortcuts}
      />
    </div>
  );
}
