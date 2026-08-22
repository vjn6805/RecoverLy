import { Routes, Route, Navigate } from 'react-router-dom';
import { MainLayout } from './components/layout';
import { Dashboard, Cases, CaseDetail, HumanReview } from './pages';

function App() {
  return (
    <Routes>
      <Route path="/" element={<MainLayout />}>
        <Route index element={<Dashboard />} />
        <Route path="cases" element={<Cases />} />
        <Route path="cases/:caseId" element={<CaseDetail />} />
        <Route path="human-review" element={<HumanReview />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;