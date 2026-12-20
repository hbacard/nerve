"use client";

// The list of conversations: open, rename, delete, and start a new one.
import { useState } from "react";
import Link from "next/link";
import { useConversations } from "@/lib/conversations";
import type { ConversationSummary } from "@/lib/api";
import { PencilIcon, PlusIcon, TrashIcon } from "@/components/message-parts";

type SidebarProps = {
  activeId: string | null;
  open: boolean;
  onClose: () => void;
  onNewChat: () => void;
  onDeleted: (id: string) => void;
};

export function Sidebar({ activeId, open, onClose, onNewChat, onDeleted }: SidebarProps) {
  const { conversations, loading, error } = useConversations();
  const groups = groupByDate(conversations);

  return (
    <>
      {/* On small screens the sidebar slides over the chat, with a dimmed backdrop */}
      {open && <div onClick={onClose} className="fixed inset-0 z-20 bg-black/30 md:hidden" aria-hidden />}

      <aside
        className={`fixed inset-y-0 left-0 z-30 flex w-72 flex-col border-r border-neutral-200 bg-neutral-50 transition-transform md:static md:translate-x-0 dark:border-neutral-800 dark:bg-neutral-900 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-14 items-center justify-between px-4">
          <Link href="/" onClick={onNewChat} className="font-semibold tracking-tight">
            Nerve
          </Link>
          <button
            onClick={onNewChat}
            title="New chat"
            className="flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-sm text-neutral-600 transition hover:bg-neutral-200 dark:text-neutral-300 dark:hover:bg-neutral-800"
          >
            <PlusIcon />
            New chat
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-2 pb-4">
          {loading && <p className="px-3 py-2 text-sm text-neutral-400">Loading…</p>}
          {error && <p className="px-3 py-2 text-sm text-red-600">{error}</p>}
          {!loading && !error && conversations.length === 0 && (
            <p className="px-3 py-2 text-sm text-neutral-400">Your conversations will appear here.</p>
          )}
          {groups.map(([label, items]) => (
            <section key={label} className="mt-4">
              <h2 className="px-3 pb-1 text-xs font-medium text-neutral-400">{label}</h2>
              <ul>
                {items.map((c) => (
                  <ConversationItem
                    key={c.id}
                    conversation={c}
                    active={c.id === activeId}
                    onOpen={onClose}
                    onDeleted={onDeleted}
                  />
                ))}
              </ul>
            </section>
          ))}
        </nav>
      </aside>
    </>
  );
}

function ConversationItem({
  conversation,
  active,
  onOpen,
  onDeleted,
}: {
  conversation: ConversationSummary;
  active: boolean;
  onOpen: () => void;
  onDeleted: (id: string) => void;
}) {
  const { rename, remove } = useConversations();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const title = conversation.title || "Untitled";

  async function saveTitle() {
    setEditing(false);
    const next = draft.trim();
    if (next && next !== conversation.title) await rename(conversation.id, next);
  }

  async function deleteConversation() {
    if (!window.confirm(`Delete "${title}"? This cannot be undone.`)) return;
    await remove(conversation.id);
    onDeleted(conversation.id);
  }

  if (editing) {
    return (
      <li className="px-1 py-0.5">
        <input
          autoFocus
          value={draft}
          maxLength={200}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={saveTitle}
          onKeyDown={(e) => {
            if (e.key === "Enter") e.currentTarget.blur();
            if (e.key === "Escape") setEditing(false);
          }}
          className="w-full rounded-lg border border-neutral-300 bg-white px-2 py-1.5 text-sm outline-none dark:border-neutral-700 dark:bg-neutral-950"
        />
      </li>
    );
  }

  return (
    <li
      className={`group flex items-center rounded-lg text-sm ${
        active ? "bg-neutral-200 dark:bg-neutral-800" : "hover:bg-neutral-100 dark:hover:bg-neutral-800/60"
      }`}
    >
      <Link
        href={`/c/${encodeURIComponent(conversation.id)}`}
        onClick={onOpen}
        title={title}
        className="min-w-0 flex-1 truncate px-3 py-2"
      >
        {title}
      </Link>
      <div className={`flex pr-1 ${active ? "" : "opacity-0 group-hover:opacity-100 focus-within:opacity-100"}`}>
        <button
          onClick={() => {
            setDraft(conversation.title ?? "");
            setEditing(true);
          }}
          title="Rename"
          className="rounded p-1.5 text-neutral-500 hover:text-neutral-900 dark:hover:text-neutral-100"
        >
          <PencilIcon />
        </button>
        <button
          onClick={deleteConversation}
          title="Delete"
          className="rounded p-1.5 text-neutral-500 hover:text-red-600"
        >
          <TrashIcon />
        </button>
      </div>
    </li>
  );
}

/** Conversations under "Today", "Previous 7 days", "Previous 30 days" and "Older", most recent first. */
function groupByDate(conversations: ConversationSummary[]): [string, ConversationSummary[]][] {
  const startOfToday = new Date();
  startOfToday.setHours(0, 0, 0, 0);
  const day = 24 * 60 * 60 * 1000;
  const groups = new Map<string, ConversationSummary[]>();
  for (const c of conversations) {
    const age = startOfToday.getTime() - new Date(c.updated_at).getTime();
    const label = age <= 0 ? "Today" : age <= 7 * day ? "Previous 7 days" : age <= 30 * day ? "Previous 30 days" : "Older";
    groups.set(label, [...(groups.get(label) ?? []), c]);
  }
  return [...groups.entries()];
}
