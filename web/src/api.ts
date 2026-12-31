import { useEffect, useRef } from "react";

export type Role = "member" | "staff";
export type Source = { name: string; url: string };
export type Quote = { text: string; guide: string; heading: string; sources: Source[] };
export type Message = {
  id: number;
  role: "member" | "assistant" | "staff";
  text: string;
  next_step: string;
  quotes: Quote[];
};
export type ChatView = { messages: Message[]; with_staff: boolean };
export type Case = {
  id: number;
  reason: string;
  summary: string;
  state: "waiting" | "with_staff" | "closed";
  is_sample: boolean;
  created_at: string;
  member: string;
};
export type CaseView = { case: Case; messages: Message[] };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function api<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Can't reach CredAssist. Check your connection and try again.");
  }
  if (!response.ok) {
    const detail = await response.json().then((data) => data.detail, () => null);
    throw new ApiError(response.status, typeof detail === "string" ? detail : "Something went wrong. Try again.");
  }
  return response.json();
}

/** Calls `reload` whenever the server says something changed, and again after a lost connection. */
export function useChanges(role: Role, reload: () => void) {
  const latest = useRef(reload);
  latest.current = reload;
  useEffect(() => {
    let socket: WebSocket;
    let timer: number;
    let stopped = false;
    const connect = () => {
      const scheme = location.protocol === "https:" ? "wss" : "ws";
      socket = new WebSocket(`${scheme}://${location.host}/api/ws/${role}`);
      socket.onopen = () => latest.current();
      socket.onmessage = () => latest.current();
      socket.onclose = () => {
        if (!stopped) timer = window.setTimeout(connect, 3000);
      };
    };
    connect();
    return () => {
      stopped = true;
      clearTimeout(timer);
      socket.close();
    };
  }, [role]);
}
