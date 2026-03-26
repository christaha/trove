import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getReadingList,
  removeFromReadingList,
  type ReadingListItem,
} from "../api/readingList";

function exportToCsv(items: ReadingListItem[]) {
  const rows = [
    ["Title", "Author", "Added"],
    ...items.map((item) => [
      item.book_title,
      item.book_author ?? "",
      new Date(item.added_at).toLocaleDateString(),
    ]),
  ];

  const csv = rows
    .map((row) => row.map((cell) => `"${cell.replace(/"/g, '""')}"`).join(","))
    .join("\n");

  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "trove-reading-list.csv";
  link.click();
  URL.revokeObjectURL(url);
}

export function ReadingListPage() {
  const queryClient = useQueryClient();

  const { data: items, isLoading, error } = useQuery({
    queryKey: ["reading-list"],
    queryFn: getReadingList,
  });

  const removeMutation = useMutation({
    mutationFn: removeFromReadingList,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reading-list"] });
    },
  });

  return (
    <div className="max-w-2xl mx-auto px-4 py-8">
      <div className="mb-6">
        <a href="/" className="text-sm text-indigo-600 hover:underline">
          ← Back to Home
        </a>
      </div>

      <div className="flex items-center justify-between mb-4">
        <h1 className="text-xl font-semibold text-gray-900">My Reading List</h1>
        {items && items.length > 0 && (
          <button
            type="button"
            onClick={() => exportToCsv(items)}
            className="text-sm text-indigo-600 hover:text-indigo-800 font-medium"
          >
            Export CSV
          </button>
        )}
      </div>

      {isLoading && (
        <div className="text-center py-12 text-gray-500">Loading reading list...</div>
      )}

      {error && (
        <div className="text-center py-12 text-red-600">
          Failed to load reading list: {error.message}
        </div>
      )}

      {!isLoading && items && items.length === 0 && (
        <div className="text-center py-12 text-gray-500">
          Your reading list is empty.{" "}
          <a href="/" className="text-indigo-600 hover:underline">
            Find some books to add!
          </a>
        </div>
      )}

      {items && items.length > 0 && (
        <div className="space-y-2">
          {items.map((item) => (
            <div
              key={item.id}
              className="bg-white rounded-lg border border-gray-200 shadow-sm px-4 py-3 flex items-center justify-between gap-3"
            >
              <div>
                <p className="font-medium text-gray-900 text-sm">{item.book_title}</p>
                {item.book_author && (
                  <p className="text-xs text-gray-500 mt-0.5">by {item.book_author}</p>
                )}
                <p className="text-xs text-gray-400 mt-1">
                  Added {new Date(item.added_at).toLocaleDateString()}
                </p>
              </div>

              <button
                type="button"
                onClick={() => removeMutation.mutate(item.id)}
                disabled={removeMutation.isPending}
                className="flex-shrink-0 text-xs text-red-500 hover:text-red-700 font-medium disabled:opacity-50"
              >
                Remove
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
