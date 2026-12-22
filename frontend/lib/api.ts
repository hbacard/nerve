// Typed calls to the backend's conversations API (forwarded by next.config.ts to FastAPI).
import type { UIMessage } from "ai";

export type ConversationSummary = {
  id: string;
  title: string | null;
  updated_at: string;
  /** In search results: a bit of the conversation around the match, or null if only the title matched. */
  snippet?: string | null;
};

export type ConversationDetail = ConversationSummary & {
  messages: UIMessage[];
  /** The last stored message: sent with the next turn, so a stale tab can't overwrite newer messages. */
  entry_id: string | null;
};

export type ModelList = {
  /** The server's default model (MODEL_NAME). */
  default: string;
  /** The models people can pick, the default first. */
  models: string[];
};

export class NotFoundError extends Error {}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (response.status === 404) throw new NotFoundError("Conversation not found.");
  if (!response.ok) throw new Error(`The server answered ${response.status}.`);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

/**
 * One answer can span several stored messages (thinking and a tool call, then the text after the tool ran).
 * While streaming, the UI shows them as one message: merge them the same way when a conversation is reopened.
 */
export function mergeAgentTurns(messages: UIMessage[]): UIMessage[] {
  const merged: UIMessage[] = [];
  for (const message of messages) {
    const previous = merged.at(-1);
    if (previous?.role === "assistant" && message.role === "assistant") {
      merged[merged.length - 1] = { ...previous, parts: [...previous.parts, ...message.parts] };
    } else {
      merged.push(message);
    }
  }
  return merged;
}

export const api = {
  listModels: () => request<ModelList>("/models"),
  listConversations: () => request<ConversationSummary[]>("/conversations"),
  searchConversations: (query: string) =>
    request<ConversationSummary[]>(`/conversations?q=${encodeURIComponent(query)}`),
  getConversation: (id: string) => request<ConversationDetail>(`/conversations/${encodeURIComponent(id)}`),
  renameConversation: (id: string, title: string) =>
    request<ConversationSummary>(`/conversations/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ title }),
    }),
  deleteConversation: (id: string) =>
    request<void>(`/conversations/${encodeURIComponent(id)}`, { method: "DELETE" }),
};
