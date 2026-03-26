import { Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { useAuth } from "./contexts/AuthContext";
import { BooksPage } from "./pages/BooksPage";
import { HomePage } from "./pages/HomePage";
import { JobPage } from "./pages/JobPage";
import { LoginPage } from "./pages/LoginPage";
import { ReadingListPage } from "./pages/ReadingListPage";
import { RegisterPage } from "./pages/RegisterPage";

function Navbar() {
  const { user, logout } = useAuth();

  return (
    <nav className="bg-white border-b border-gray-200 sticky top-0 z-10">
      <div className="max-w-4xl mx-auto px-4 py-3 flex items-center justify-between">
        <a href="/" className="font-bold text-gray-900 text-lg">
          Trove
        </a>
        <div className="flex items-center gap-4 text-sm">
          <a href="/books" className="text-gray-600 hover:text-gray-900">
            Books
          </a>
          {user ? (
            <>
              <a href="/reading-list" className="text-gray-600 hover:text-gray-900">
                Reading List
              </a>
              <button
                type="button"
                onClick={logout}
                className="text-gray-500 hover:text-gray-900"
              >
                Sign out
              </button>
            </>
          ) : (
            <>
              <a href="/login" className="text-gray-600 hover:text-gray-900">
                Sign in
              </a>
              <a
                href="/register"
                className="bg-indigo-600 text-white px-3 py-1.5 rounded-lg hover:bg-indigo-700 font-medium"
              >
                Register
              </a>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}

export function App() {
  return (
    <>
      <Navbar />
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/jobs/:id" element={<JobPage />} />
        <Route
          path="/books"
          element={
            <ProtectedRoute>
              <BooksPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/reading-list"
          element={
            <ProtectedRoute>
              <ReadingListPage />
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}
