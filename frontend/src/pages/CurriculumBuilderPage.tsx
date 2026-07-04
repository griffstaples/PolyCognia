import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { curriculumChat, generateHierarchy, expandCurriculum, type HierarchyData } from '../api';
import ChatWindow, { type Message } from '../components/ChatWindow';

export default function CurriculumBuilderPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [sessionId, setSessionId] = useState<number | undefined>();
  const [loading, setLoading] = useState(false);
  const [hierarchy, setHierarchy] = useState<HierarchyData | null>(null);
  const navigate = useNavigate();

  const handleSend = async (text: string) => {
    setMessages((prev) => [...prev, { role: 'user', content: text }]);
    setLoading(true);

    try {
      const res = await curriculumChat(text, sessionId);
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

  const handleGenerateHierarchy = async () => {
    if (!sessionId) return;
    setLoading(true);

    try {
      const res = await generateHierarchy(sessionId);
      setSessionId(res.session_id);
      setHierarchy(res.hierarchy);
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `**${res.hierarchy.title}**\n\n${res.hierarchy.description}\n\nHierarchy generated with ${countTopics(res.hierarchy.topics)} topics. Review it below and click "Expand Full Curriculum" when ready, or keep chatting to adjust.` },
      ]);
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : 'Something went wrong';
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `Error generating hierarchy: ${errMsg}` },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleExpand = async () => {
    if (!sessionId || !hierarchy) return;
    setLoading(true);

    setMessages((prev) => [
      ...prev,
      { role: 'user', content: 'Looks good! Expanding with full details...' },
    ]);

    try {
      const res = await expandCurriculum(sessionId, hierarchy);
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: 'Curriculum created! Redirecting...' },
      ]);
      setTimeout(() => navigate(`/curriculum/${res.curriculum_id}`), 1500);
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : 'Something went wrong';
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `Error expanding curriculum: ${errMsg}` },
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

      {/* Action buttons */}
      {sessionId && !hierarchy && (
        <div className="mt-4">
          <button
            onClick={handleGenerateHierarchy}
            disabled={loading}
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg font-medium transition-colors disabled:opacity-50"
          >
            Generate Hierarchy
          </button>
          <span className="text-gray-400 text-sm ml-3">
            Click when you're done discussing to generate the topic structure
          </span>
        </div>
      )}

      {hierarchy && (
        <div className="mt-4 space-y-3">
          <div className="border border-gray-700 rounded-lg p-4 max-h-96 overflow-y-auto">
            <h3 className="text-white font-medium mb-2">{hierarchy.title}</h3>
            {hierarchy.topics.map((topic) => (
              <HierarchyNode key={topic.id} topic={topic} depth={0} />
            ))}
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={handleExpand}
              disabled={loading}
              className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg font-medium transition-colors disabled:opacity-50"
            >
              Expand Full Curriculum
            </button>
            <button
              onClick={() => setHierarchy(null)}
              disabled={loading}
              className="px-4 py-2 bg-gray-700 hover:bg-gray-600 text-gray-300 rounded-lg font-medium transition-colors disabled:opacity-50"
            >
              Regenerate
            </button>
            <span className="text-gray-400 text-sm">
              or keep chatting to refine, then regenerate
            </span>
          </div>
        </div>
      )}
    </div>
  );
}

interface HierarchyNodeTopic {
  id: string;
  title: string;
  children: HierarchyNodeTopic[];
}

function HierarchyNode({ topic, depth }: { topic: HierarchyNodeTopic; depth: number }) {
  const hasChildren = topic.children && topic.children.length > 0;
  return (
    <div style={{ marginLeft: depth * 16 }}>
      <div className="text-gray-300 text-sm py-0.5">
        {hasChildren ? '▸ ' : '• '}{topic.title}
      </div>
      {hasChildren && topic.children.map((child) => (
        <HierarchyNode key={child.id} topic={child} depth={depth + 1} />
      ))}
    </div>
  );
}

function countTopics(topics: HierarchyNodeTopic[]): number {
  let count = 0;
  for (const t of topics) {
    count += 1;
    if (t.children) count += countTopics(t.children);
  }
  return count;
}
