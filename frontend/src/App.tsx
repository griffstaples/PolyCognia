import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { isLoggedIn } from './api';
import Layout from './components/Layout';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import CurriculumBuilderPage from './pages/CurriculumBuilderPage';
import CurriculumViewPage from './pages/CurriculumViewPage';
import LecturePage from './pages/LecturePage';
import ExamPage from './pages/ExamPage';
import HomeworkPage from './pages/HomeworkPage';
import KnowledgePage from './pages/KnowledgePage';
import ChatPage from './pages/ChatPage';
import ProfilePage from './pages/ProfilePage';

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  if (!isLoggedIn()) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/*"
          element={
            <ProtectedRoute>
              <Layout>
                <Routes>
                  <Route path="/" element={<ChatPage />} />
                  <Route path="/dashboard" element={<DashboardPage />} />
                  <Route path="/build" element={<CurriculumBuilderPage />} />
                  <Route path="/curriculum/:id" element={<CurriculumViewPage />} />
                  <Route path="/lecture/:topicId" element={<LecturePage />} />
                  <Route path="/exam" element={<ExamPage />} />
                  <Route path="/homework" element={<HomeworkPage />} />
                  <Route path="/knowledge" element={<KnowledgePage />} />
                  <Route path="/profile" element={<ProfilePage />} />
                </Routes>
              </Layout>
            </ProtectedRoute>
          }
        />
      </Routes>
    </BrowserRouter>
  );
}
