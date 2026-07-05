const API = import.meta.env.VITE_API_URL || '/api';

function getToken(): string | null {
  return localStorage.getItem('token');
}

export function setToken(token: string) {
  localStorage.setItem('token', token);
}

export function clearToken() {
  localStorage.removeItem('token');
}

export function isLoggedIn(): boolean {
  return !!getToken();
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API}${path}`, { ...options, headers });

  if (res.status === 401) {
    clearToken();
    window.location.href = '/login';
    throw new Error('Unauthorized');
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || res.statusText);
  }
  return res.json();
}

// Auth
export const login = (password: string) =>
  request<{ access_token: string }>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ password }),
  });

// Dashboard
export const getDashboard = () => request<DashboardStats>('/dashboard');

// Curricula
export const listCurricula = () => request<Curriculum[]>('/curricula');
export const getCurriculum = (id: number) => request<Curriculum>(`/curricula/${id}`);
export const getTopics = (id: number) => request<Topic[]>(`/curricula/${id}/topics`);
export const deleteCurriculum = (id: number) =>
  request(`/curricula/${id}`, { method: 'DELETE' });
export const curriculumChat = (message: string, sessionId?: number) =>
  request<ChatResponse>('/curricula/chat', {
    method: 'POST',
    body: JSON.stringify({ message, session_id: sessionId }),
  });
export const generateHierarchy = (sessionId: number) =>
  request<GenerateHierarchyResponse>('/curricula/generate-hierarchy', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId }),
  });
export const expandCurriculum = (sessionId: number, hierarchy?: HierarchyData) =>
  request<ExpandResponse>('/curricula/expand', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, hierarchy }),
  });

// Lecture
export const lectureChat = (message: string, topicId: number, sessionId?: number) =>
  request<LectureChatResponse>('/lecture/chat', {
    method: 'POST',
    body: JSON.stringify({ message, topic_id: topicId, session_id: sessionId }),
  });
export const markStudied = (topicId: number) =>
  request('/lecture/mark-studied/' + topicId, { method: 'POST' });

// Quiz
export const getDueTopics = () => request<DueTopic[]>('/quiz/due');
export const startQuiz = (topicId?: number) =>
  request<QuizStartResponse>('/quiz/start', {
    method: 'POST',
    body: JSON.stringify({ topic_id: topicId }),
  });
export const submitAnswer = (sessionId: number, answer: string) =>
  request<QuizAnswerResponse>('/quiz/answer', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, answer }),
  });
export const nextQuestion = (sessionId: number) =>
  request<NextQuestionResponse>('/quiz/next', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId }),
  });

// Types
export interface DashboardStats {
  total_curricula: number;
  total_topics: number;
  topics_studied: number;
  topics_due: number;
  average_mastery: number;
  curricula: { id: number; title: string; topic_count: number; studied_count: number; mastery: number }[];
}

export interface Curriculum {
  id: number;
  title: string;
  description: string;
  created_at: string;
  topic_count: number;
}

export interface Topic {
  id: number;
  slug: string;
  title: string;
  description: string;
  order: number;
  importance: string;
  estimated_hours: number | null;
  difficulty: number | null;
  prerequisites: string[];
  outcomes: string[];
  parent_id: number | null;
  children: Topic[];
}

export interface ChatResponse {
  reply: string;
  session_id: number;
}

export interface HierarchyTopic {
  id: string;
  title: string;
  children: HierarchyTopic[];
}

export interface HierarchyData {
  title: string;
  description: string;
  topics: HierarchyTopic[];
}

export interface GenerateHierarchyResponse {
  hierarchy: HierarchyData;
  session_id: number;
}

export interface ExpandResponse {
  curriculum_id: number;
}

export interface LectureChatResponse {
  reply: string;
  session_id: number;
}

export interface DueTopic {
  topic_id: number;
  topic_title: string;
  curriculum_title: string;
  mastery_score: number;
  last_reviewed: string | null;
  urgency: 'overdue' | 'due' | 'upcoming';
}

export interface QuizStartResponse {
  session_id: number;
  topic_id: number;
  topic_title: string;
  question: string;
  question_type: string;
}

export interface NextQuestionResponse {
  question: string;
  question_type: string;
  question_number: number;
}

export interface QuizAnswerResponse {
  accuracy: number;
  concision: number;
  completeness: number;
  feedback: string;
  weak_points: string[];
  correct_answer: string;
  mastery_score: number;
  next_review_in: string;
  question_number: number;
}
