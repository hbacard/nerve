"use client";

// The models people can pick, and the one they picked (remembered in this browser).
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "@/lib/api";

const STORAGE_KEY = "nerve.model";

type ModelsContextValue = {
  /** The models offered, the server's default first. Empty until loaded. */
  models: string[];
  /** The server's default model (MODEL_NAME). */
  defaultModel: string | null;
  /** The model the next message will use. */
  selected: string | null;
  select: (model: string) => void;
};

const ModelsContext = createContext<ModelsContextValue | null>(null);

export function ModelsProvider({ children }: { children: ReactNode }) {
  const [models, setModels] = useState<string[]>([]);
  const [defaultModel, setDefaultModel] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    api
      .listModels()
      .then(({ default: fallback, models }) => {
        setModels(models);
        setDefaultModel(fallback);
        // Keep the model picked last time, if it is still offered.
        const remembered = readStoredModel();
        setSelected(remembered && models.includes(remembered) ? remembered : fallback);
      })
      .catch(() => {
        // No list: messages go out without a model, and the server uses its default.
      });
  }, []);

  const select = useCallback((model: string) => {
    setSelected(model);
    try {
      window.localStorage.setItem(STORAGE_KEY, model);
    } catch {
      // Storage can be unavailable (private mode): the choice then lasts until the page is closed.
    }
  }, []);

  const value = useMemo(() => ({ models, defaultModel, selected, select }), [models, defaultModel, selected, select]);
  return <ModelsContext.Provider value={value}>{children}</ModelsContext.Provider>;
}

export function useModels(): ModelsContextValue {
  const value = useContext(ModelsContext);
  if (!value) throw new Error("useModels must be used inside <ModelsProvider>.");
  return value;
}

function readStoredModel(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}
