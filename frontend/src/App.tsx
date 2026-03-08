import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Login } from './presentation/pages/Login';
import { Register } from './presentation/pages/Register';
import { MainLayout } from './presentation/layouts/MainLayout';
import { ProtectedRoute } from './presentation/components/ProtectedRoute';
import { Dashboard } from './presentation/pages/Dashboard';
import { NewJob } from './presentation/pages/NewJob';
import { JobDetail } from './presentation/pages/JobDetail';

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />

        <Route path="/" element={
          <ProtectedRoute>
            <MainLayout />
          </ProtectedRoute>
        }>
          <Route index element={<Dashboard />} />
          <Route path="new" element={<NewJob />} />
          <Route path="jobs/:jobId" element={<JobDetail />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
};

export default App;
