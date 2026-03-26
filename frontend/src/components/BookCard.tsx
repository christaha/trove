import { useState } from "react";
import type { BookMention } from "../api/jobs";
import { addToReadingList } from "../api/readingList";
import { useAuth } from "../contexts/AuthContext";
import { SentimentBadge } from "./SentimentBadge";

interface BookCardProps {
  book: BookMention;
}

export function BookCard({ book }: BookCardProps) {
  const { user } = useAuth();
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);
  const [expanded, setExpanded] = useState(false);

  async function handleAddToList() {
    if (!user || saved || saving) return;
    setSaving(true);
    try {
      await addToReadingList({
        book_title: book.title,
        book_author: book.author,
        source_video_id: book.video_id,
      });
      setSaved(true);
    } catch {
      // silently fail; could show a toast in a more complete app
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="bg-white rounded-lg border border-gray-200 shadow-sm p-4 flex flex-col gap-3">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold text-gray-900 text-base">{book.title}</h3>
          {book.author && (
            <p className="text-sm text-gray-500 mt-0.5">by {book.author}</p>
          )}
        </div>
        <SentimentBadge sentiment={book.sentiment} />
      </div>

      {book.evidence && (
        <div>
          <button
            type="button"
            className="text-xs text-blue-600 hover:text-blue-800 underline"
            onClick={() => setExpanded((e) => !e)}
          >
            {expanded ? "Hide quote" : "Show quote"}
          </button>
          {expanded && (
            <blockquote className="mt-2 pl-3 border-l-2 border-gray-300 text-sm text-gray-600 italic">
              {book.evidence}
            </blockquote>
          )}
        </div>
      )}

      <button
        type="button"
        onClick={handleAddToList}
        disabled={!user || saved || saving}
        className={`mt-auto self-start px-3 py-1.5 rounded text-sm font-medium transition-colors ${
          saved
            ? "bg-green-100 text-green-700 cursor-default"
            : !user
              ? "bg-gray-100 text-gray-400 cursor-not-allowed"
              : "bg-indigo-600 text-white hover:bg-indigo-700 active:bg-indigo-800"
        }`}
      >
        {saved ? "Saved" : saving ? "Saving..." : "Add to Reading List"}
      </button>
    </div>
  );
}
