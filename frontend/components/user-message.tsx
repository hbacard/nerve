"use client";

// A message the user wrote: a bubble on the right, which can be edited to ask again differently.
import { useState } from "react";
import type { UIMessage } from "ai";
import { PencilIcon } from "@/components/message-parts";

type UserMessageProps = {
  message: UIMessage;
  /** False while an answer is streaming. */
  canEdit: boolean;
  /** Send the new text in place of this message. Everything after it is replaced. */
  onEdit: (text: string) => void;
};

export function UserMessage({ message, canEdit, onEdit }: UserMessageProps) {
  const text = message.parts.map((p) => (p.type === "text" ? p.text : "")).join("");
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(text);

  function save() {
    const next = draft.trim();
    if (!next) return;
    setEditing(false);
    if (next !== text.trim()) onEdit(next);
  }

  if (editing) {
    return (
      <div className="flex justify-end">
        <div className="w-full max-w-[80%] rounded-3xl bg-neutral-100 p-3 dark:bg-neutral-800">
          <textarea
            autoFocus
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                save();
              }
              if (e.key === "Escape") setEditing(false);
            }}
            aria-label="Edit your message"
            className="field-sizing-content max-h-60 w-full resize-none bg-transparent px-2 py-1 outline-none"
          />
          <div className="mt-2 flex justify-end gap-2">
            <button
              onClick={() => setEditing(false)}
              className="rounded-full px-3 py-1.5 text-sm text-neutral-600 hover:bg-neutral-200 dark:text-neutral-300 dark:hover:bg-neutral-700"
            >
              Cancel
            </button>
            <button
              onClick={save}
              disabled={!draft.trim()}
              className="rounded-full bg-neutral-900 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-30 dark:bg-white dark:text-neutral-900"
            >
              Send
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="group/question flex flex-col items-end gap-1">
      <div className="max-w-[80%] rounded-3xl bg-neutral-100 px-5 py-3 whitespace-pre-wrap dark:bg-neutral-800">
        {text}
      </div>
      {canEdit && (
        <button
          onClick={() => {
            setDraft(text);
            setEditing(true);
          }}
          title="Edit message"
          className="flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs text-neutral-500 opacity-0 transition group-hover/question:opacity-100 hover:bg-neutral-100 hover:text-neutral-900 focus:opacity-100 dark:hover:bg-neutral-800 dark:hover:text-neutral-100"
        >
          <PencilIcon />
          Edit
        </button>
      )}
    </div>
  );
}
