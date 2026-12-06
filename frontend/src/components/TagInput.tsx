import { Plus, X } from "lucide-react";
import { useId, useMemo, useState } from "react";

/** Multi-select with suggestions from the data plus free-text custom entries. */
export function TagInput({ label, value, onChange, suggestions = [], placeholder, max = 30, testId, renderLabel }: {
  label: string;
  value: string[];
  onChange: (v: string[]) => void;
  suggestions?: string[];
  placeholder?: string;
  max?: number;
  testId?: string;
  renderLabel?: (v: string) => string;
}) {
  const [q, setQ] = useState("");
  const listId = useId();
  const show = renderLabel ?? ((v: string) => v);
  const matches = useMemo(() => {
    const s = q.trim().toLowerCase();
    const pool = suggestions.filter((x) => !value.includes(x));
    return (s ? pool.filter((x) => show(x).toLowerCase().includes(s)) : pool).slice(0, 12);
  }, [q, suggestions, value, show]);
  const add = (v: string) => {
    const t = v.trim();
    if (!t || value.includes(t) || value.length >= max) return;
    onChange([...value, t]);
    setQ("");
  };
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={listId} className="text-xs font-semibold uppercase tracking-wider text-text-3">
        {label}
      </label>
      {value.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label={`Selected ${label}`}>
          {value.map((v) => (
            <li key={v}>
              <button
                type="button"
                onClick={() => onChange(value.filter((x) => x !== v))}
                className="inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 text-xs font-semibold text-black"
              >
                {show(v)}
                <X className="size-3" aria-label={`Remove ${show(v)}`} />
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        <input
          id={listId}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              add(matches.length && !suggestions.includes(q.trim()) && renderLabel ? matches[0] : q);
            }
          }}
          placeholder={placeholder ?? "Type to search or add your own"}
          data-testid={testId}
          className="h-11 min-w-0 flex-1 rounded-full bg-surface-2 px-4 text-sm outline-none ring-1 ring-line placeholder:text-text-3 focus:ring-2 focus:ring-brand"
        />
        {!renderLabel && (
          <button
            type="button"
            onClick={() => add(q)}
            disabled={!q.trim()}
            className="inline-flex h-11 items-center gap-1 rounded-full bg-surface-3 px-4 text-sm font-semibold disabled:opacity-40"
          >
            <Plus className="size-4" aria-hidden /> Add
          </button>
        )}
      </div>
      {matches.length > 0 && (
        <div className="flex flex-wrap gap-1.5" role="group" aria-label={`Suggestions for ${label}`}>
          {matches.map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => add(m)}
              className="rounded-full bg-surface-2 px-3 py-1 text-xs font-medium text-text-2 ring-1 ring-line hover:bg-surface-3 hover:text-text"
            >
              + {show(m)}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
