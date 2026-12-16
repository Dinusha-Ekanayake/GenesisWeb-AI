"use client";

import { useState } from "react";
import { Plus, X } from "lucide-react";
import { addItem, removeItem } from "./planEdits";

type ListEditorProps = {
  label: string;
  hint?: string;
  items: string[];
  placeholder: string;
  onChange: (next: string[]) => void;
  describe?: (item: string) => string[];
  disabled?: boolean;
};

export function ListEditor({ label, hint, items, placeholder, onChange, describe, disabled }: ListEditorProps) {
  const [draft, setDraft] = useState("");
  const inputId = `list-editor-${label.toLowerCase().replace(/\s+/g, "-")}`;

  const commit = () => {
    const next = addItem(items, draft);
    if (next !== items) onChange(next);
    setDraft("");
  };

  return (
    <section className="flex flex-col gap-2" aria-label={label}>
      <div className="flex items-baseline justify-between gap-2">
        <label htmlFor={inputId} className="text-sm font-semibold text-foreground">
          {label} <span className="font-normal text-[color:var(--text-tertiary)]">({items.length})</span>
        </label>
        {hint && <span className="text-xs text-[color:var(--text-tertiary)]">{hint}</span>}
      </div>

      {items.length === 0 ? (
        <p className="text-xs text-[color:var(--text-secondary)]">None yet.</p>
      ) : (
        <ul className="flex flex-wrap gap-2">
          {items.map((item) => {
            const details = describe ? describe(item) : [];
            return (
              <li
                key={item}
                className="inline-flex items-center gap-1.5 rounded-sm border border-border bg-surface-base px-2 py-1 text-xs text-foreground"
                title={details.join(", ") || undefined}
              >
                <span>{item}</span>
                {details.length > 0 && (
                  <span className="text-[color:var(--text-tertiary)]">{details.length} fields</span>
                )}
                <button
                  type="button"
                  onClick={() => onChange(removeItem(items, item))}
                  disabled={disabled}
                  aria-label={`Remove ${item}`}
                  className="rounded-sm p-0.5 text-[color:var(--text-secondary)] hover:bg-surface-hover hover:text-foreground disabled:opacity-50"
                >
                  <X className="h-3 w-3" aria-hidden="true" />
                </button>
              </li>
            );
          })}
        </ul>
      )}

      <div className="flex gap-2">
        <input
          id={inputId}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              commit();
            }
          }}
          placeholder={placeholder}
          disabled={disabled}
          className="min-w-0 flex-1 rounded-sm border border-border bg-surface-base px-2 py-1.5 text-sm text-foreground placeholder:text-[color:var(--text-tertiary)] disabled:opacity-50"
        />
        <button
          type="button"
          onClick={commit}
          disabled={disabled || !draft.trim()}
          aria-label={`Add to ${label}`}
          className="inline-flex items-center gap-1 rounded-sm border border-border bg-surface-base px-2 py-1.5 text-xs font-medium text-foreground hover:bg-surface-hover disabled:opacity-50"
        >
          <Plus className="h-3 w-3" aria-hidden="true" />
          Add
        </button>
      </div>
    </section>
  );
}
