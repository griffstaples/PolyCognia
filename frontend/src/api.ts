// All calls to the backend, plus the types they return.

const API = import.meta.env.VITE_API_URL || '/api';

export const isLoggedIn = () => !!localStorage.getItem('token');
export const setToken = (token: string) => localStorage.setItem('token', token);
export const clearToken = () => localStorage.removeItem('token');

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {};
  // Let the browser set Content-Type for file uploads (FormData).
  if (!(options.body instanceof FormData)) headers['Content-Type'] = 'application/json';
  const token = localStorage.getItem('token');
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`${API}${path}`, { ...options, headers });

  if (res.status === 401 && path !== '/auth/login') {
    clearToken();
    window.location.href = '/login';
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || res.statusText);
  }
  return res.json();
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: 'POST', body: body instanceof FormData ? body : JSON.stringify(body ?? {}) });

// Auth & status
export const login = (password: string) => post<{ access_token: string }>('/auth/login', { password });
export const getHealth = () => request<{ status: string; llm_configured: boolean }>('/health');

// Dashboard & knowledge
export const getDashboard = () => request<Dashboard>('/dashboard');
export const getKnowledge = () => request<Concept[]>('/knowledge');
export const getConnector = () => request<{ path: string }>('/connector');

// Where the backend lives (the connector URL is on the backend, not the frontend).
export const backendOrigin = () =>
  API.startsWith('http') ? new URL(API).origin : window.location.origin;

// Profile: what you tell the AI about yourself (added to every prompt)
export const getProfile = () => request<{ about_me: string }>('/profile');
export const saveProfile = (about_me: string) =>
  request<{ about_me: string }>('/profile', { method: 'PUT', body: JSON.stringify({ about_me }) });

// Curricula
export const getCurriculum = (id: number) => request<Curriculum>(`/curricula/${id}`);
export const getTopics = (id: number) => request<Topic[]>(`/curricula/${id}/topics`);
export const deleteCurriculum = (id: number) => request(`/curricula/${id}`, { method: 'DELETE' });
export const generateCurriculum = (goal: string) => post<Curriculum>('/curricula/generate', { goal });
export const reviseCurriculum = (id: number, instruction: string) =>
  post<Curriculum>(`/curricula/${id}/revise`, { instruction });

// Lecture
export const getLectureTopic = (topicId: number) =>
  request<{ id: number; title: string; description: string }>(`/lecture/topic/${topicId}`);
export const lectureChat = (message: string, topicId: number, sessionId?: number) =>
  post<{ reply: string; session_id: number }>('/lecture/chat', { message, topic_id: topicId, session_id: sessionId });
export const markStudied = (topicId: number) => post(`/lecture/mark-studied/${topicId}`);

// Exam
export const startExam = (scope: { topic_id?: number; curriculum_id?: number }) =>
  post<{ session_id: number; title: string; question: Question }>('/exam/start', scope);
export const answerQuestion = (sessionId: number, answer: string, moveOn = false) =>
  post<{ follow_up: string | null; grade: Grade | null }>(`/exam/${sessionId}/answer`, { answer, move_on: moveOn });
export const nextQuestion = (sessionId: number) => post<Question>(`/exam/${sessionId}/next`);
export const getExam = (sessionId: number) => request<ExamSummary>(`/exam/${sessionId}`);
export const transcribe = (audio: Blob, hint: string) => {
  const form = new FormData();
  form.append('audio', audio, 'answer.webm');
  form.append('hint', hint);
  return post<{ text: string }>('/exam/transcribe', form);
};

// Free play: an open conversation that quizzes you and saves grades to the knowledge model
export const sendFreePlay = (message: string, sessionId?: number) =>
  post<{ session_id: number; reply: FreePlayMessage }>('/freeplay', { message, session_id: sessionId });
export const listFreePlay = () => request<{ id: number; title: string; updated_at: string }[]>('/freeplay');
export const getFreePlay = (sessionId: number) =>
  request<{ id: number; title: string; messages: FreePlayMessage[] }>(`/freeplay/${sessionId}`);

// Homework
export const listHomework = () => request<HomeworkProblem[]>('/homework');
export const generateHomework = (sessionId: number) => post<HomeworkProblem[]>('/homework/generate', { session_id: sessionId });
export const submitHomework = (id: number, answer: string) => post<HomeworkProblem>(`/homework/${id}/submit`, { answer });

// ── Types ──

export interface Dashboard {
  concepts_due: number;
  concepts_studied: number;
  curricula: { id: number; title: string; topic_count: number; studied_count: number; mastery: number }[];
}

export interface Concept {
  node_id: number;
  name: string;
  topic_id: number | null;
  curriculum_title: string;
  mastery: number;
  review_count: number;
  due: boolean;
  next_review: string;
  strengths: string[];
  weak_points: string[];
}

export interface Curriculum {
  id: number;
  title: string;
  description: string;
  created_at: string;
}

export interface Topic {
  id: number;
  slug: string;
  title: string;
  description: string;
  importance: string;
  estimated_hours: number | null;
  difficulty: number | null;
  prerequisites: string[];
  outcomes: string[];
  children: Topic[];
}

export interface Question {
  topic_id: number;
  topic_title: string;
  question: string;
  question_type: string;
}

export interface Grade {
  accuracy: number;
  depth: number;
  clarity: number;
  feedback: string;
  model_answer: string;
  strengths: string[];
  weak_points: string[];
  mastery: number;
  next_review: string;
}

export interface ExamSummary {
  title: string;
  results: { topic_title: string; question: string; accuracy: number; depth: number; clarity: number }[];
}

export interface SavedGrade {
  concept: string;
  score: number; // 0-10
  mastery: number; // 0-1, after this answer
  next_review: string;
}

export interface FreePlayMessage {
  role: 'user' | 'assistant';
  content: string;
  saved: SavedGrade[];
}

export interface HomeworkProblem {
  id: number;
  topic_title: string;
  title: string;
  kind: string;
  prompt: string;
  user_answer: string;
  score: number | null;
  feedback: string;
  model_solution: string;
  created_at: string;
}
