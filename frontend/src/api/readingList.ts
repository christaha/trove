import { apiFetch } from "./client";

export interface ReadingListItem {
  id: string;
  book_title: string;
  book_author: string | null;
  source_video_id: string | null;
  added_at: string;
}

export interface AddToReadingListPayload {
  book_title: string;
  book_author?: string | null;
  source_video_id?: string | null;
}

export async function getReadingList(): Promise<ReadingListItem[]> {
  return apiFetch<ReadingListItem[]>("/api/reading-list");
}

export async function addToReadingList(
  payload: AddToReadingListPayload,
): Promise<ReadingListItem> {
  return apiFetch<ReadingListItem>("/api/reading-list", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function removeFromReadingList(id: string): Promise<void> {
  return apiFetch<void>(`/api/reading-list/${id}`, {
    method: "DELETE",
  });
}
