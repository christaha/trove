import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { getJob } from "../api/jobs";
import { BookCard } from "../components/BookCard";

const STATUS_STEPS = [
  { key: "PENDING", label: "Pending" },
  { key: "TRANSCRIBING", label: "Extracting content" },
  { key: "ANALYZING", label: "Analyzing with AI" },
  { key: "COMPLETE", label: "Complete" },
];

function StatusProgress({ status }: { status: string }) {
  const currentIndex = STATUS_STEPS.findIndex((s) => s.key === status);

  return (
    <div className="flex items-center gap-2 mb-6">
      {STATUS_STEPS.map((step, i) => {
        const isDone = currentIndex > i;
        const isCurrent = currentIndex === i;
        const isFailed = status === "FAILED";

        return (
          <div key={step.key} className="flex items-center gap-2">
            <div
              className={`flex items-center gap-1.5 text-sm ${
                isFailed && isCurrent
                  ? "text-red-600"
                  : isDone
                    ? "text-green-600"
                    : isCurrent
                      ? "text-indigo-600 font-medium"
                      : "text-gray-400"
              }`}
            >
              <span
                className={`w-5 h-5 rounded-full flex items-center justify-center text-xs ${
                  isFailed && isCurrent
                    ? "bg-red-100 text-red-600"
                    : isDone
                      ? "bg-green-100 text-green-600"
                      : isCurrent
                        ? "bg-indigo-100 text-indigo-600"
                        : "bg-gray-100 text-gray-400"
                }`}
              >
                {isDone ? "✓" : i + 1}
              </span>
              <span className="hidden sm:inline">{step.label}</span>
            </div>
            {i < STATUS_STEPS.length - 1 && (
              <div
                className={`h-px w-6 ${isDone ? "bg-green-300" : "bg-gray-200"}`}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

export function JobPage() {
  const { id } = useParams<{ id: string }>();

  const { data: job, error } = useQuery({
    queryKey: ["job", id],
    queryFn: () => getJob(id!),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (status === "COMPLETE" || status === "FAILED") return false;
      return 3000;
    },
    enabled: !!id,
  });

  if (error) {
    return (
      <div className="max-w-2xl mx-auto px-4 py-16 text-center">
        <p className="text-red-600">Failed to load job: {error.message}</p>
      </div>
    );
  }

  if (!job) {
    return (
      <div className="max-w-2xl mx-auto px-4 py-16 text-center">
        <div className="animate-pulse text-gray-500">Loading job...</div>
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto px-4 py-8">
      <div className="mb-6">
        <a href="/" className="text-sm text-indigo-600 hover:underline">
          ← Submit another URL
        </a>
      </div>

      <h1 className="text-xl font-semibold text-gray-900 mb-4">Processing Results</h1>

      <StatusProgress status={job.status} />

      {job.status === "FAILED" && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-6">
          <p className="text-sm font-medium text-red-800">Processing failed</p>
          {job.error && (
            <p className="text-sm text-red-600 mt-1">{job.error}</p>
          )}
        </div>
      )}

      {job.status !== "COMPLETE" && job.status !== "FAILED" && (
        <div className="flex items-center gap-2 text-sm text-gray-500 mb-6">
          <div className="w-4 h-4 border-2 border-indigo-400 border-t-transparent rounded-full animate-spin" />
          Processing your video...
        </div>
      )}

      {job.book_mentions.length > 0 && (
        <div>
          <h2 className="text-base font-medium text-gray-700 mb-3">
            {job.book_mentions.length} book{job.book_mentions.length !== 1 ? "s" : ""} found
          </h2>
          <div className="space-y-3">
            {job.book_mentions.map((book) => (
              <BookCard key={book.id} book={book} />
            ))}
          </div>
        </div>
      )}

      {job.status === "COMPLETE" && job.book_mentions.length === 0 && (
        <p className="text-gray-500 text-sm">No book mentions were found in this post.</p>
      )}
    </div>
  );
}
