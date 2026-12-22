"use client";

// A compact menu in the input box to pick the model for the next messages.
import { useModels } from "@/lib/models";

export function ModelPicker({ disabled }: { disabled?: boolean }) {
  const { models, defaultModel, selected, select } = useModels();
  if (models.length < 2 || !selected) return null; // nothing to choose from

  return (
    <label className="relative flex min-w-0 items-center">
      <span className="sr-only">Model</span>
      <select
        value={selected}
        disabled={disabled}
        onChange={(e) => select(e.target.value)}
        title="Model for the next messages"
        className="max-w-56 cursor-pointer appearance-none truncate rounded-full bg-transparent py-1.5 pr-7 pl-3 text-sm text-neutral-600 transition outline-none hover:bg-neutral-100 disabled:cursor-default disabled:opacity-50 dark:text-neutral-300 dark:hover:bg-neutral-800"
      >
        {models.map((model) => (
          <option key={model} value={model}>
            {model === defaultModel ? `${model} (default)` : model}
          </option>
        ))}
      </select>
      <svg
        className="pointer-events-none absolute right-2.5 text-neutral-400"
        width="12"
        height="12"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden
      >
        <path d="m6 9 6 6 6-6" />
      </svg>
    </label>
  );
}
