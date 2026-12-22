"use client";

// One conversation: the messages, streaming from the agent, and the box to write in.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useChat } from "@ai-sdk/react";
import { DefaultChatTransport, isToolUIPart, type UIMessage } from "ai";
import { Streamdown } from "streamdown";
import { code } from "@streamdown/code";
import { useConversations } from "@/lib/conversations";
import { useModels } from "@/lib/models";
import { ModelPicker } from "@/components/model-picker";
import { answerText, CopyButton, MenuIcon, RetryIcon, Thoughts, ToolCall } from "@/components/message-parts";
import { UserMessage } from "@/components/user-message";

// Talks to the backend. The server keeps the history, so only the new message is sent.
const transport = new DefaultChatTransport({
  api: "/api/chat",
  prepareSendMessagesRequest: ({ id, messages, trigger, messageId, body }) => ({
    body: { ...body, id, trigger, messageId, messages: messages.slice(-1) },
  }),
});

type ChatProps = {
  /** The conversation id, also the URL: /c/{id}. */
  id: string;
  initialMessages?: UIMessage[];
  /** The last stored message of a reopened conversation (see ConversationDetail.entry_id). */
  initialEntryId?: string | null;
  /** Called with the id when the first message of a new conversation is sent. */
  onStarted?: (id: string) => void;
  onOpenSidebar: () => void;
};

export function Chat({ id, initialMessages, initialEntryId = null, onStarted, onOpenSidebar }: ChatProps) {
  const { conversations, refresh } = useConversations();
  const { selected: model } = useModels();
  const title = conversations.find((c) => c.id === id)?.title;

  // The backend saves each turn and tells us the id of the last stored message. We send it back with
  // the next turn, so a turn written in an older tab is refused instead of overwriting newer messages.
  const entryId = useRef<string | null>(initialEntryId);

  // useChat keeps the message list and streams each answer into it as it arrives.
  const { messages, sendMessage, regenerate, status, stop, error } = useChat({
    id,
    messages: initialMessages,
    transport,
    onData: (part) => {
      if (part.type === "data-conversation-saved") {
        const ids = (part.data as { entry_ids: string[] }).entry_ids;
        if (ids.length) entryId.current = ids[ids.length - 1];
      }
    },
    onFinish: () => void refresh(), // the sidebar shows the new title and order
  });
  const [input, setInput] = useState("");
  const busy = status === "submitted" || status === "streaming";

  // Scroll to the bottom whenever a new piece of the answer arrives.
  const bottomRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  /** Sent with every turn: the last stored message this tab knows about, and the picked model. */
  function requestBody() {
    return { pydanticAiEntryId: entryId.current, ...(model ? { model } : {}) };
  }

  function send() {
    if (!input.trim() || busy) return;
    if (messages.length === 0) onStarted?.(id);
    sendMessage({ text: input }, { body: requestBody() });
    setInput("");
  }

  return (
    <main className="flex h-dvh min-w-0 flex-1 flex-col bg-white text-neutral-900 dark:bg-neutral-950 dark:text-neutral-100">
      {/* Top bar: the sidebar button on small screens, and the conversation's title */}
      <header className="flex h-14 items-center gap-2 px-4">
        <button
          onClick={onOpenSidebar}
          title="Show conversations"
          className="rounded-lg p-2 text-neutral-500 hover:bg-neutral-100 md:hidden dark:hover:bg-neutral-800"
        >
          <MenuIcon />
        </button>
        <span className="truncate text-sm font-medium text-neutral-600 dark:text-neutral-300">{title ?? ""}</span>
      </header>

      {/* Conversation area: takes all the free height and scrolls */}
      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto w-full max-w-3xl px-4 py-8">
          {messages.length === 0 && (
            <div className="mt-[25vh] text-center">
              <h1 className="text-3xl font-semibold tracking-tight">How can I help?</h1>
              <p className="mt-2 text-neutral-500">Ask anything to get started.</p>
            </div>
          )}

          <div className="space-y-6">
            {messages.map((m, index) =>
              m.role === "user" ? (
                // User: grey bubble on the right. Editing it sends the new text in its place: the server
                // replaces that turn and everything after it, and keeps the old version as a branch.
                <UserMessage
                  key={m.id}
                  message={m}
                  canEdit={!busy}
                  onEdit={(text) => sendMessage({ text, messageId: m.id }, { body: requestBody() })}
                />
              ) : (
                // Assistant: reasoning (collapsible) + plain text, full width, like Claude
                <div key={m.id} className="group/answer space-y-3">
                  {m.parts.map((p, i) => {
                    if (isToolUIPart(p)) return <ToolCall key={i} part={p} />;
                    if (p.type === "reasoning") return <Thoughts key={i} text={p.text} streaming={p.state === "streaming"} />;
                    if (p.type === "text" && p.text.trim())
                      return (
                        // Streamdown turns the Markdown into HTML (titles, lists, tables, code with colours).
                        // isAnimating tells it the text is still arriving, so half-written Markdown stays tidy.
                        <Streamdown
                          key={i}
                          plugins={{ code }}
                          isAnimating={busy && index === messages.length - 1}
                          className="leading-7"
                        >
                          {p.text}
                        </Streamdown>
                      );
                    return null;
                  })}

                  {/* Actions under the answer, once it is complete */}
                  {!(busy && index === messages.length - 1) && (
                    <div
                      className={
                        // the latest answer always shows its actions, older ones only on hover
                        index === messages.length - 1
                          ? "flex gap-1"
                          : "flex gap-1 opacity-0 transition group-hover/answer:opacity-100"
                      }
                    >
                      {answerText(m) && <CopyButton text={answerText(m)} />}
                      {index === messages.length - 1 && (
                        // Ask the agent again: the server replaces this answer, keeping the old one as a branch.
                        <ActionButton title="Retry" onClick={() => regenerate({ messageId: m.id, body: requestBody() })}>
                          <RetryIcon />
                          Retry
                        </ActionButton>
                      )}
                    </div>
                  )}
                </div>
              ),
            )}

            {status === "submitted" && <div className="animate-pulse text-neutral-400">Thinking…</div>}
            {error && <ChatError message={error.message} />}
            <div ref={bottomRef} />
          </div>
        </div>
      </div>

      {/* Input area: stays at the bottom */}
      <div className="mx-auto w-full max-w-3xl px-4 pb-6">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            send();
          }}
          className="rounded-3xl border border-neutral-200 bg-white p-3 shadow-lg shadow-neutral-200/50 transition focus-within:border-neutral-400 dark:border-neutral-800 dark:bg-neutral-900 dark:shadow-none"
        >
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              // Enter sends, Shift+Enter makes a new line
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send();
              }
            }}
            rows={2}
            placeholder="Message Nerve…"
            className="field-sizing-content max-h-60 w-full resize-none bg-transparent px-2 py-1 text-base outline-none placeholder:text-neutral-400"
          />
          <div className="flex items-center justify-between gap-2">
            <ModelPicker disabled={busy} />
            <div className="ml-auto">
              {busy ? (
                <button
                  type="button"
                  onClick={stop}
                  className="rounded-full bg-neutral-900 px-4 py-2 text-sm font-medium text-white dark:bg-white dark:text-neutral-900"
                >
                  Stop
                </button>
              ) : (
                <button
                  type="submit"
                  disabled={!input.trim()}
                  className="rounded-full bg-neutral-900 px-4 py-2 text-sm font-medium text-white transition disabled:opacity-30 dark:bg-white dark:text-neutral-900"
                >
                  Send
                </button>
              )}
            </div>
          </div>
        </form>
        <p className="mt-2 text-center text-xs text-neutral-400">Enter to send · Shift+Enter for a new line</p>
      </div>
    </main>
  );
}

function ActionButton({ title, onClick, children }: { title: string; onClick: () => void; children: ReactNode }) {
  return (
    <button
      onClick={onClick}
      title={title}
      className="flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs text-neutral-500 transition hover:bg-neutral-100 hover:text-neutral-900 dark:hover:bg-neutral-800 dark:hover:text-neutral-100"
    >
      {children}
    </button>
  );
}

function ChatError({ message }: { message: string }) {
  return (
    <div className="flex items-center gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
      <span className="flex-1">Error: {message}</span>
      <button onClick={() => window.location.reload()} className="font-medium underline underline-offset-2">
        Reload
      </button>
    </div>
  );
}
