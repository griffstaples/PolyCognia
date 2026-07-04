import { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { getCurriculum, getTopics, type Curriculum, type Topic } from '../api';

export default function CurriculumViewPage() {
  const { id } = useParams<{ id: string }>();
  const [curriculum, setCurriculum] = useState<Curriculum | null>(null);
  const [topics, setTopics] = useState<Topic[]>([]);

  useEffect(() => {
    if (!id) return;
    getCurriculum(Number(id)).then(setCurriculum);
    getTopics(Number(id)).then(setTopics);
  }, [id]);

  if (!curriculum) return <div className="text-gray-500 mt-10">Loading...</div>;

  return (
    <div className="space-y-6">
      <div>
        <Link to="/" className="text-indigo-400 hover:text-indigo-300 text-sm">&larr; Dashboard</Link>
        <h1 className="text-2xl font-semibold text-white mt-2">{curriculum.title}</h1>
        {curriculum.description && (
          <p className="text-gray-400 mt-1">{curriculum.description}</p>
        )}
      </div>

      <div className="space-y-2">
        {topics.map((topic) => (
          <TopicNode key={topic.id} topic={topic} depth={0} />
        ))}
      </div>

      {topics.length === 0 && (
        <p className="text-gray-500">No topics yet.</p>
      )}
    </div>
  );
}

const importanceBadge: Record<string, string> = {
  core: 'bg-indigo-600/20 text-indigo-400',
  recommended: 'bg-yellow-600/20 text-yellow-400',
  optional: 'bg-gray-600/20 text-gray-400',
};

const difficultyLabel: Record<number, string> = {
  1: 'Introductory',
  2: 'Beginner',
  3: 'Intermediate',
  4: 'Advanced',
  5: 'Expert',
};

function TopicNode({ topic, depth }: { topic: Topic; depth: number }) {
  const [expanded, setExpanded] = useState(depth < 2);
  const hasChildren = topic.children && topic.children.length > 0;

  return (
    <div style={{ marginLeft: depth * 20 }}>
      <div className="flex items-center gap-2 py-2 px-3 rounded-lg hover:bg-gray-900 group">
        {hasChildren ? (
          <button
            onClick={() => setExpanded(!expanded)}
            className="text-gray-500 hover:text-white w-5 text-sm"
          >
            {expanded ? '▼' : '▶'}
          </button>
        ) : (
          <span className="w-5 text-gray-700 text-center text-xs">•</span>
        )}
        <span className="text-white flex-1">{topic.title}</span>
        {topic.importance && topic.importance !== 'core' && (
          <span className={`text-xs px-1.5 py-0.5 rounded ${importanceBadge[topic.importance] || ''}`}>
            {topic.importance}
          </span>
        )}
        {topic.difficulty != null && (
          <span className="text-xs text-gray-500">{difficultyLabel[topic.difficulty] || `L${topic.difficulty}`}</span>
        )}
        {topic.estimated_hours != null && (
          <span className="text-xs text-gray-500">{topic.estimated_hours}h</span>
        )}
        <div className="opacity-0 group-hover:opacity-100 flex gap-1 transition-opacity">
          <Link
            to={`/lecture/${topic.id}`}
            className="text-xs px-2 py-1 bg-indigo-600 hover:bg-indigo-500 rounded text-white transition-colors"
          >
            Study
          </Link>
          <Link
            to={`/quiz/${topic.id}`}
            className="text-xs px-2 py-1 bg-gray-700 hover:bg-gray-600 rounded text-gray-300 transition-colors"
          >
            Quiz
          </Link>
        </div>
      </div>
      {topic.description && (
        <p className="text-gray-500 text-sm ml-10 mb-1">{topic.description}</p>
      )}
      {topic.prerequisites && topic.prerequisites.length > 0 && (
        <p className="text-gray-600 text-xs ml-10 mb-1">
          Prerequisites: {topic.prerequisites.join(', ')}
        </p>
      )}
      {topic.outcomes && topic.outcomes.length > 0 && expanded && (
        <ul className="text-gray-500 text-xs ml-12 mb-1 list-disc list-inside">
          {topic.outcomes.map((o, i) => (
            <li key={i}>{o}</li>
          ))}
        </ul>
      )}
      {expanded && hasChildren && (
        <div>
          {topic.children.map((child) => (
            <TopicNode key={child.id} topic={child} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  );
}
