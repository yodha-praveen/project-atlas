import { useMemo, useRef, useState } from "react";

interface MultiSelectProps {
  label: string;
  options: string[];
  selected: string[];
  onChange: (next: string[]) => void;
  placeholder?: string;
}

export function SearchableMultiSelect({
  label,
  options,
  selected,
  onChange,
  placeholder = "Search or add...",
}: MultiSelectProps) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const selectedLower = new Set(selected.map((s) => s.toLowerCase()));
    return options
      .filter((opt) => !selectedLower.has(opt.toLowerCase()))
      .filter((opt) => !q || opt.toLowerCase().includes(q))
      .slice(0, 60);
  }, [options, selected, query]);

  const trimmed = query.trim();
  const exactExists =
    selected.some((s) => s.toLowerCase() === trimmed.toLowerCase()) ||
    options.some((o) => o.toLowerCase() === trimmed.toLowerCase());

  function addItem(item: string) {
    const cleaned = item.trim();
    if (!cleaned) return;
    if (!selected.some((s) => s.toLowerCase() === cleaned.toLowerCase())) {
      onChange([...selected, cleaned]);
    }
    setQuery("");
  }

  function removeItem(item: string) {
    onChange(selected.filter((s) => s !== item));
  }

  return (
    <div
      className="field select-box"
      ref={containerRef}
      onBlur={(e) => {
        if (!containerRef.current?.contains(e.relatedTarget as Node)) {
          setOpen(false);
        }
      }}
    >
      <span>{label}</span>
      {selected.length > 0 && (
        <div className="chips-list">
          {selected.map((item) => (
            <span key={item} className="chip">
              {item}
              <button
                type="button"
                className="chip-remove"
                aria-label={`Remove ${item}`}
                onClick={() => removeItem(item)}
              >
                &times;
              </button>
            </span>
          ))}
        </div>
      )}
      <input
        type="text"
        value={query}
        placeholder={placeholder}
        onFocus={() => setOpen(true)}
        onChange={(e) => {
          setQuery(e.target.value);
          setOpen(true);
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter" && trimmed) {
            e.preventDefault();
            if (filtered.length > 0 && !exactExists) {
              addItem(trimmed);
            } else if (filtered.length > 0) {
              addItem(filtered[0]);
            } else {
              addItem(trimmed);
            }
          }
        }}
      />
      {open && (filtered.length > 0 || (trimmed && !exactExists)) && (
        <div className="dropdown-list" role="listbox">
          {trimmed && !exactExists && (
            <button
              type="button"
              className="dropdown-item dropdown-custom"
              onMouseDown={(e) => {
                e.preventDefault();
                addItem(trimmed);
              }}
            >
              + Add &ldquo;{trimmed}&rdquo;
            </button>
          )}
          {filtered.map((opt) => (
            <button
              key={opt}
              type="button"
              className="dropdown-item"
              onMouseDown={(e) => {
                e.preventDefault();
                addItem(opt);
              }}
            >
              {opt}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

interface SingleSelectProps {
  label: string;
  options: string[];
  value: string;
  onChange: (next: string) => void;
  placeholder?: string;
}

export function SearchableSingleSelect({
  label,
  options,
  value,
  onChange,
  placeholder = "Search...",
}: SingleSelectProps) {
  const [query, setQuery] = useState(value);
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return options
      .filter((opt) => !q || opt.toLowerCase().includes(q))
      .slice(0, 60);
  }, [options, query]);

  function pick(next: string) {
    onChange(next);
    setQuery(next);
    setOpen(false);
  }

  return (
    <div
      className="field select-box"
      ref={containerRef}
      onBlur={(e) => {
        if (!containerRef.current?.contains(e.relatedTarget as Node)) {
          setOpen(false);
        }
      }}
    >
      <span>{label}</span>
      <div className="input-with-clear">
        <input
          type="text"
          value={query}
          placeholder={placeholder}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            setQuery(e.target.value);
            onChange(e.target.value);
            setOpen(true);
          }}
        />
        {query && (
          <button
            type="button"
            className="clear-btn"
            aria-label={`Clear ${label}`}
            onClick={() => {
              setQuery("");
              onChange("");
            }}
          >
            &times;
          </button>
        )}
      </div>
      {open && filtered.length > 0 && (
        <div className="dropdown-list" role="listbox">
          {filtered.map((opt) => (
            <button
              key={opt}
              type="button"
              className={opt === value ? "dropdown-item active" : "dropdown-item"}
              onMouseDown={(e) => {
                e.preventDefault();
                pick(opt);
              }}
            >
              {opt}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
