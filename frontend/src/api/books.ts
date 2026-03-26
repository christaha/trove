import { apiFetch } from "./client";
import type { BookMention } from "./jobs";

export interface BooksFilter {
  sentiment?: string;
  q?: string;
}

export async function getBooks(filter?: BooksFilter): Promise<BookMention[]> {
  const params = new URLSearchParams();
  if (filter?.sentiment) params.set("sentiment", filter.sentiment);
  if (filter?.q) params.set("q", filter.q);

  const query = params.toString();
  const path = query ? `/api/books?${query}` : "/api/books";

  return apiFetch<BookMention[]>(path);
}
