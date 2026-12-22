"use client";

// The pieces of a message: reasoning, tool calls, the copy button, and small icons.
import { useState } from "react";
import { getToolName, type UIMessage } from "ai";

// The agent's reasoning, folded by default. Click the title to show or hide it.
// <details> is a plain HTML element that already knows how to open and close.
export function Thoughts({ text, streaming }: { text: string; streaming: boolean }) {
  if (!text.trim()) return null;
  return (
    <details className="group rounded-2xl border border-neutral-200 px-4 py-2 dark:border-neutral-800">
      <summary className="flex cursor-pointer list-none items-center gap-2 text-sm text-neutral-500 select-none">
        <span className="transition group-open:rotate-90">›</span>
        <span className={streaming ? "animate-pulse" : ""}>{streaming ? "Thinking…" : "Show thinking"}</span>
      </summary>
      <div className="mt-2 border-l-2 border-neutral-200 pl-3 text-sm leading-6 whitespace-pre-wrap text-neutral-500 dark:border-neutral-700">
        {text}
      </div>
    </details>
  );
}

// A tool your agent called: its name, then what it received and returned, folded by default.
type ToolPart = Parameters<typeof getToolName>[0];

export function ToolCall({ part }: { part: ToolPart }) {
  const running = part.state === "input-streaming" || part.state === "input-available";
  const failed = part.state === "output-error";
  return (
    <details className="group rounded-2xl border border-neutral-200 px-4 py-2 dark:border-neutral-800">
      <summary className="flex cursor-pointer list-none items-center gap-2 text-sm text-neutral-500 select-none">
        <span className="transition group-open:rotate-90">›</span>
        <span className={running ? "animate-pulse" : ""}>
          {running ? "Running" : failed ? "Failed" : "Used"} tool{" "}
          <code className="rounded bg-neutral-100 px-1.5 py-0.5 text-xs dark:bg-neutral-800">{getToolName(part)}</code>
        </span>
      </summary>
      <div className="mt-2 space-y-2 text-xs text-neutral-500">
        <ToolData label="Input" value={part.input} />
        {part.state === "output-available" && <ToolData label="Output" value={part.output} />}
        {failed && <ToolData label="Error" value={part.errorText} />}
      </div>
    </details>
  );
}

function ToolData({ label, value }: { label: string; value: unknown }) {
  const text = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  return (
    <div>
      <div className="mb-1 font-medium">{label}</div>
      <pre className="overflow-x-auto rounded-lg bg-neutral-50 p-2 font-mono whitespace-pre-wrap dark:bg-neutral-900">
        {text}
      </pre>
    </div>
  );
}

// The whole answer as Markdown: every text part, without the reasoning.
export function answerText(message: UIMessage): string {
  return message.parts
    .map((p) => (p.type === "text" ? p.text : ""))
    .join("")
    .trim();
}

// Copies the text to the clipboard and shows "Copied" for two seconds.
export function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <button
      onClick={copy}
      title="Copy answer"
      className="flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs text-neutral-500 transition hover:bg-neutral-100 hover:text-neutral-900 dark:hover:bg-neutral-800 dark:hover:text-neutral-100"
    >
      {copied ? <CheckIcon /> : <CopyIcon />}
      {copied ? "Copied" : "Copy"}
    </button>
  );
}

// Small inline icons (no extra package needed)
export function PlusIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <path d="M12 5v14M5 12h14" />
    </svg>
  );
}

export function CopyIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="9" y="9" width="12" height="12" rx="2" />
      <path d="M5 15V5a2 2 0 0 1 2-2h10" />
    </svg>
  );
}

export function CheckIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 6 9 17l-5-5" />
    </svg>
  );
}

export function MenuIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <path d="M4 6h16M4 12h16M4 18h16" />
    </svg>
  );
}

export function PencilIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" />
    </svg>
  );
}

export function TrashIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" />
    </svg>
  );
}

export function RetryIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 12a9 9 0 0 1 15.5-6.2L21 8M21 3v5h-5M21 12a9 9 0 0 1-15.5 6.2L3 16M3 21v-5h5" />
    </svg>
  );
}

export function SearchIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="11" cy="11" r="7" />
      <path d="m20 20-3.5-3.5" />
    </svg>
  );
}

export function CloseIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <path d="M18 6 6 18M6 6l12 12" />
    </svg>
  );
}
