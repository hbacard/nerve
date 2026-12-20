"use client";

// Which conversation is on screen, from the URL: "/" is a new chat, "/c/{id}" a saved one.
// The shell lives in the root layout, so a chat keeps streaming when its URL changes from "/" to "/c/{id}".
import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import type { UIMessage } from "ai";
import { Chat } from "@/components/chat";
import { Sidebar } from "@/components/sidebar";
import { api, mergeAgentTurns, NotFoundError } from "@/lib/api";

export function AppShell() {
  const pathname = usePathname();
  const router = useRouter();
  const routeId = pathname?.startsWith("/c/") ? decodeURIComponent(pathname.slice(3)) : null;

  // The id of the next new chat, and the ids of chats started in this tab (already on screen, no need to load).
  const [draftId, setDraftId] = useState(() => crypto.randomUUID());
  const [started, setStarted] = useState<ReadonlySet<string>>(new Set());
  const [sidebarOpen, setSidebarOpen] = useState(false);

  // Coming back to "/" (with the browser's back button, say) after a chat was started there:
  // give the next chat a fresh id. Adjusting state while rendering, as React recommends for this.
  const [previousRoute, setPreviousRoute] = useState(routeId);
  if (routeId !== previousRoute) {
    setPreviousRoute(routeId);
    if (routeId === null && started.has(draftId)) setDraftId(crypto.randomUUID());
  }

  function newChat() {
    setSidebarOpen(false);
    if (routeId === null && !started.has(draftId)) return; // already on an empty new chat
    setDraftId(crypto.randomUUID());
    router.push("/");
  }

  function onStarted(id: string) {
    setStarted((ids) => new Set(ids).add(id));
    // Give the new conversation its own URL without reloading the page (the answer is streaming).
    window.history.replaceState(null, "", `/c/${encodeURIComponent(id)}`);
  }

  function onDeleted(id: string) {
    if (id === routeId) newChat();
  }

  const chatId = routeId ?? draftId;
  const fresh = routeId === null || started.has(routeId);

  return (
    <div className="flex h-dvh w-full overflow-hidden">
      <Sidebar
        activeId={routeId}
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        onNewChat={newChat}
        onDeleted={onDeleted}
      />
      {fresh ? (
        <Chat key={chatId} id={chatId} onStarted={onStarted} onOpenSidebar={() => setSidebarOpen(true)} />
      ) : (
        <SavedChat key={chatId} id={chatId} onOpenSidebar={() => setSidebarOpen(true)} onNewChat={newChat} />
      )}
    </div>
  );
}

type Loaded =
  | { state: "loading" }
  | { state: "ready"; messages: UIMessage[]; entryId: string | null }
  | { state: "missing" }
  | { state: "failed"; message: string };

/** A saved conversation: load its messages, then show it like any chat. */
function SavedChat({ id, onOpenSidebar, onNewChat }: { id: string; onOpenSidebar: () => void; onNewChat: () => void }) {
  const [loaded, setLoaded] = useState<Loaded>({ state: "loading" });

  useEffect(() => {
    let cancelled = false;
    api
      .getConversation(id)
      .then((c) => !cancelled && setLoaded({ state: "ready", messages: mergeAgentTurns(c.messages), entryId: c.entry_id }))
      .catch((e: unknown) => {
        if (cancelled) return;
        if (e instanceof NotFoundError) setLoaded({ state: "missing" });
        else setLoaded({ state: "failed", message: e instanceof Error ? e.message : "Could not load it." });
      });
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (loaded.state === "ready") {
    return <Chat id={id} initialMessages={loaded.messages} initialEntryId={loaded.entryId} onOpenSidebar={onOpenSidebar} />;
  }
  return (
    <main className="flex flex-1 items-center justify-center p-8 text-center text-neutral-500">
      {loaded.state === "loading" && <p className="animate-pulse">Loading the conversation…</p>}
      {loaded.state === "missing" && (
        <div>
          <p>This conversation doesn&apos;t exist, or was deleted.</p>
          <button onClick={onNewChat} className="mt-3 font-medium text-neutral-900 underline underline-offset-2 dark:text-neutral-100">
            Start a new chat
          </button>
        </div>
      )}
      {loaded.state === "failed" && <p className="text-red-600">Could not load the conversation: {loaded.message}</p>}
    </main>
  );
}
