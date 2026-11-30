import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { LoginPage } from "./pages/LoginPage";
import { PlaceholderPage } from "./pages/PlaceholderPage";
import { RegisterPage } from "./pages/RegisterPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30_000,
    },
  },
});

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            <Route element={<ProtectedRoute />}>
              <Route element={<Layout />}>
                <Route
                  path="/recommendations"
                  element={
                    <PlaceholderPage
                      title="Recommendations"
                      description="Ranked AI/ML opportunities with match reasons (Phase E5)."
                    />
                  }
                />
                <Route
                  path="/opportunities"
                  element={
                    <PlaceholderPage
                      title="Opportunities"
                      description="Browse, filter, and search internships and jobs (Phase E4)."
                    />
                  }
                />
                <Route
                  path="/startups"
                  element={
                    <PlaceholderPage
                      title="Startups"
                      description="AI startup directory (Phase E4)."
                    />
                  }
                />
                <Route
                  path="/saved"
                  element={
                    <PlaceholderPage
                      title="Saved Opportunities"
                      description="Your bookmarked postings (Phase E6)."
                    />
                  }
                />
                <Route
                  path="/applications"
                  element={
                    <PlaceholderPage
                      title="Applications"
                      description="Track stages and deadlines (Phase E6)."
                    />
                  }
                />
                <Route
                  path="/profile"
                  element={
                    <PlaceholderPage
                      title="Career Profile"
                      description="Target roles, skills, and preferences (Phase E3)."
                    />
                  }
                />
              </Route>
            </Route>

            <Route path="*" element={<Navigate to="/recommendations" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}
