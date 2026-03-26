import { apiFetch } from "./client";

export type JobStatus =
  | "PENDING"
  | "TRANSCRIBING"
  | "ANALYZING"
  | "COMPLETE"
  | "FAILED";

export interface BookMention {
  id: string;
  video_id: string;
  title: string;
  author: string | null;
  sentiment: "RECOMMENDED" | "NOT_RECOMMENDED" | "MENTIONED";
  evidence: string | null;
  source_type: string;
}

export interface Job {
  id: string;
  status: JobStatus;
  book_mentions: BookMention[];
  error: string | null;
}

export async function submitJob(urls: string[]): Promise<Job[]> {
  return apiFetch<Job[]>("/api/jobs", {
    method: "POST",
    body: JSON.stringify({ urls }),
  });
}

export async function getJob(id: string): Promise<Job> {
  return apiFetch<Job>(`/api/jobs/${id}`);
}
