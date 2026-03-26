import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { submitJob } from "../api/jobs";
import { useAuth } from "../contexts/AuthContext";

const TIKTOK_URL_PATTERN = /https?:\/\/(www\.)?tiktok\.com\/.+/i;

function validateUrls(raw: string): { urls: string[]; errors: string[] } {
  const lines = raw
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);
  const errors: string[] = [];
  const urls: string[] = [];

  for (const line of lines) {
    if (TIKTOK_URL_PATTERN.test(line)) {
      urls.push(line);
    } else {
      errors.push(`Invalid TikTok URL: ${line}`);
    }
  }

  return { urls, errors };
}

export function HomePage() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [rawInput, setRawInput] = useState("");
  const [validationErrors, setValidationErrors] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitError(null);

    const { urls, errors } = validateUrls(rawInput);

    if (errors.length > 0) {
      setValidationErrors(errors);
      return;
    }

    if (urls.length === 0) {
      setValidationErrors(["Please enter at least one TikTok URL."]);
      return;
    }

    setValidationErrors([]);
    setSubmitting(true);

    try {
      const jobs = await submitJob(urls);
      if (jobs.length === 1) {
        navigate(`/jobs/${jobs[0].id}`);
      } else {
        // Navigate to first job; user can check others
        navigate(`/jobs/${jobs[0].id}`);
      }
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Submission failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-2xl mx-auto px-4 py-16">
        <div className="text-center mb-10">
          <h1 className="text-4xl font-bold text-gray-900 mb-3">Trove</h1>
          <p className="text-lg text-gray-600">
            Paste TikTok BookTok URLs to extract book recommendations automatically.
          </p>
        </div>

        {!user && (
          <div className="mb-6 bg-amber-50 border border-amber-200 rounded-lg px-4 py-3 text-sm text-amber-800">
            <strong>Note:</strong> Log in to save books to your reading list.
          </div>
        )}

        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label
                htmlFor="urls"
                className="block text-sm font-medium text-gray-700 mb-2"
              >
                TikTok URLs
                <span className="ml-1 text-gray-400 font-normal">(one per line)</span>
              </label>
              <textarea
                id="urls"
                value={rawInput}
                onChange={(e) => {
                  setRawInput(e.target.value);
                  setValidationErrors([]);
                }}
                rows={5}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-y"
                placeholder={`https://www.tiktok.com/@booktokuser/video/1234567890\nhttps://www.tiktok.com/@booktokuser/photo/9876543210`}
              />
            </div>

            {validationErrors.length > 0 && (
              <ul className="text-sm text-red-600 bg-red-50 border border-red-200 rounded px-4 py-3 space-y-1">
                {validationErrors.map((e, i) => (
                  <li key={i}>{e}</li>
                ))}
              </ul>
            )}

            {submitError && (
              <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded px-3 py-2">
                {submitError}
              </p>
            )}

            <button
              type="submit"
              disabled={submitting || !rawInput.trim()}
              className="w-full bg-indigo-600 text-white rounded-lg py-2.5 text-sm font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              {submitting ? "Submitting..." : "Extract Books"}
            </button>
          </form>
        </div>

        <div className="mt-8 flex justify-center gap-6 text-sm text-gray-500">
          <a href="/books" className="hover:text-gray-800">All Books</a>
          {user && <a href="/reading-list" className="hover:text-gray-800">Reading List</a>}
        </div>
      </div>
    </div>
  );
}
