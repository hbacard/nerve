"use client"; // this page runs in the browser (it has state and handles typing)

import { useEffect, useRef, useState } from "react";
import { useChat } from "@ai-sdk/react";
import { DefaultChatTransport } from "ai";
import { Streamdown } from "streamdown";
import { code } from "@streamdown/code";

export default function Page() {
  // useChat keeps the message list and streams each answer into it as it arrives.
  const { messages, sendMessage, status, stop, error } = useChat({
    transport: new DefaultChatTransport({ api: "/api/chat" }),
  });
  const [input, setInput] = useState("");
  const busy = status === "submitted" || status === "streaming";

  // Scroll to the bottom whenever a new piece of the answer arrives.
  const bottomRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  function send() {
    if (!input.trim() || busy) return;
    sendMessage({ text: input });
    setInput("");
  }

  return (
    <main className="flex h-dvh flex-col bg-white text-neutral-900 dark:bg-neutral-950 dark:text-neutral-100">
      {/* Conversation area: takes all the free height and scrolls */}
      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto w-full max-w-3xl px-4 py-8">
          {messages.length === 0 && (
            <div className="mt-[25vh] text-center">
              <h1 className="text-3xl font-semibold tracking-tight">Comment puis-je aider ?</h1>
              <p className="mt-2 text-neutral-500">Pose une question pour commencer.</p>
            </div>
          )}

          <div className="space-y-6">
            {messages.map((m, index) =>
              m.role === "user" ? (
                // User: grey bubble on the right
                <div key={m.id} className="flex justify-end">
                  <div className="max-w-[80%] rounded-3xl bg-neutral-100 px-5 py-3 whitespace-pre-wrap dark:bg-neutral-800">
                    {m.parts.map((p, i) => (p.type === "text" ? <span key={i}>{p.text}</span> : null))}
                  </div>
                </div>
              ) : (
                // Assistant: reasoning (collapsible) + plain text, full width, like Claude
                <div key={m.id} className="space-y-3">
                  {m.parts.map((p, i) => {
                    if (p.type === "reasoning") return <Thoughts key={i} text={p.text} streaming={p.state === "streaming"} />;
                    if (p.type === "text")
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
                </div>
              ),
            )}

            {status === "submitted" && <div className="animate-pulse text-neutral-400">Réflexion…</div>}
            {error && <p className="text-sm text-red-600">Erreur : {error.message}</p>}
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
            placeholder="Écris ton message…"
            className="field-sizing-content max-h-60 w-full resize-none bg-transparent px-2 py-1 text-base outline-none placeholder:text-neutral-400"
          />
          <div className="flex justify-end">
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
                Envoyer
              </button>
            )}
          </div>
        </form>
        <p className="mt-2 text-center text-xs text-neutral-400">Entrée pour envoyer · Maj+Entrée pour aller à la ligne</p>
      </div>
    </main>
  );
}

// The agent's reasoning, folded by default. Click the title to show or hide it.
// <details> is a plain HTML element that already knows how to open and close.
function Thoughts({ text, streaming }: { text: string; streaming: boolean }) {
  if (!text.trim()) return null;
  return (
    <details className="group rounded-2xl border border-neutral-200 px-4 py-2 dark:border-neutral-800">
      <summary className="flex cursor-pointer list-none items-center gap-2 text-sm text-neutral-500 select-none">
        <span className="transition group-open:rotate-90">›</span>
        <span className={streaming ? "animate-pulse" : ""}>{streaming ? "Réflexion en cours…" : "Voir la réflexion"}</span>
      </summary>
      <div className="mt-2 border-l-2 border-neutral-200 pl-3 text-sm leading-6 whitespace-pre-wrap text-neutral-500 dark:border-neutral-700">
        {text}
      </div>
    </details>
  );
}
