import { Navigate, Route, Routes } from "react-router-dom";

import { Layout } from "./components/Layout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { TransitionProvider } from "./components/TransitionProvider";
import { CatalogPage } from "./pages/CatalogPage";
import { KanbanPage } from "./pages/KanbanPage";
import { LoginPage } from "./pages/LoginPage";
import { RequestCreatePage } from "./pages/RequestCreatePage";
import { RequestsPage } from "./pages/RequestsPage";

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoute />}>
        <Route
          element={
            <TransitionProvider>
              <Layout />
            </TransitionProvider>
          }
        >
          <Route path="/requests" element={<RequestsPage />} />
          <Route path="/requests/new" element={<RequestCreatePage />} />
          <Route path="/kanban" element={<KanbanPage />} />
          <Route path="/catalog" element={<CatalogPage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/requests" replace />} />
    </Routes>
  );
}
