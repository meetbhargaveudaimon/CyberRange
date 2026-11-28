import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import AppLayout from './components/AppLayout';
import { PublicOnly, RequireAuth } from './components/RouteGuards';
import Landing from './pages/Landing';
import { Login, Register } from './pages/Auth';
import Onboarding from './pages/Onboarding';
import Dashboard from './pages/Dashboard';
import Roadmap from './pages/Roadmap';
import { Academy, Lesson } from './pages/Academy';
import Quiz from './pages/Quiz';
import { LabsHome, LabDetail, LabWorkspace } from './pages/Labs';
import CTF from './pages/CTF';
import { Missions, Skills, Achievements, Profile, SettingsPage, Help, Admin } from './pages/Other';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<PublicOnly><Login /></PublicOnly>} />
        <Route path="/register" element={<PublicOnly><Register /></PublicOnly>} />
        <Route path="/onboarding" element={<RequireAuth><Onboarding /></RequireAuth>} />
        <Route path="/app" element={<RequireAuth><AppLayout /></RequireAuth>}>
          <Route index element={<Dashboard />} />
          <Route path="roadmap" element={<Roadmap />} />
          <Route path="academy" element={<Academy />} />
          <Route path="academy/lesson" element={<Lesson />} />
          <Route path="quiz" element={<Quiz />} />
          <Route path="labs" element={<LabsHome />} />
          <Route path="labs/:id" element={<LabDetail />} />
          <Route path="labs/:id/run" element={<LabWorkspace />} />
          <Route path="ctf" element={<CTF />} />
          <Route path="missions" element={<Missions />} />
          <Route path="skills" element={<Skills />} />
          <Route path="achievements" element={<Achievements />} />
          <Route path="profile" element={<Profile />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="help" element={<Help />} />
          <Route path="admin" element={<RequireAuth roles={['admin']}><Admin /></RequireAuth>} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
