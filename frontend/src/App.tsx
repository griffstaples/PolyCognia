import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { isLoggedIn } from './api';
import Layout from './components/Layout';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import CurriculumBuilderPage from './pages/CurriculumBuilderPage';
import CurriculumViewPage from './pages/CurriculumViewPage';
import LecturePage from './pages/LecturePage';
import QuizPage from './pages/QuizPage';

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
                  <Route path="/" element={<DashboardPage />} />
                  <Route path="/build" element={<CurriculumBuilderPage />} />
                  <Route path="/curriculum/:id" element={<CurriculumViewPage />} />
                  <Route path="/lecture/:topicId" element={<LecturePage />} />
                  <Route path="/quiz" element={<QuizPage />} />
                  <Route path="/quiz/:topicId" element={<QuizPage />} />
                </Routes>
              </Layout>
            </ProtectedRoute>
          }
        />
      </Routes>
    </BrowserRouter>
  );
}
