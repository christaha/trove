import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { getBooks } from "../api/books";
import { BookCard } from "../components/BookCard";

const SENTIMENT_OPTIONS = [
  { value: "", label: "All" },
  { value: "RECOMMENDED", label: "Recommended" },
  { value: "NOT_RECOMMENDED", label: "Not Recommended" },
  { value: "MENTIONED", label: "Mentioned" },
];

export function BooksPage() {
  const [sentiment, setSentiment] = useState("");
  const [searchQuery, setSearchQuery] = useState("");

  const { data: books, isLoading, error } = useQuery({
    queryKey: ["books", sentiment],
    queryFn: () => getBooks({ sentiment: sentiment || undefined }),
  });

  const filteredBooks = books?.filter((book) =>
    searchQuery
      ? book.title.toLowerCase().includes(searchQuery.toLowerCase())
      : true,
  );

  return (
    <div className="max-w-2xl mx-auto px-4 py-8">
      <div className="mb-6">
        <a href="/" className="text-sm text-indigo-600 hover:underline">
          ← Back to Home
        </a>
      </div>

      <h1 className="text-xl font-semibold text-gray-900 mb-4">All Extracted Books</h1>

      <div className="flex flex-col sm:flex-row gap-3 mb-6">
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="Search by title..."
          className="flex-1 border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />

        <div className="flex gap-1">
          {SENTIMENT_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => setSentiment(opt.value)}
              className={`px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
                sentiment === opt.value
                  ? "bg-indigo-600 text-white"
                  : "bg-gray-100 text-gray-700 hover:bg-gray-200"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {isLoading && (
        <div className="text-center py-12 text-gray-500">Loading books...</div>
      )}

      {error && (
        <div className="text-center py-12 text-red-600">
          Failed to load books: {error.message}
        </div>
      )}

      {!isLoading && filteredBooks && filteredBooks.length === 0 && (
        <div className="text-center py-12 text-gray-500">
          No books found.{" "}
          <a href="/" className="text-indigo-600 hover:underline">
            Submit a TikTok URL to get started.
          </a>
        </div>
      )}

      {filteredBooks && filteredBooks.length > 0 && (
        <div className="space-y-3">
          {filteredBooks.map((book) => (
            <BookCard key={book.id} book={book} />
          ))}
        </div>
      )}
    </div>
  );
}
