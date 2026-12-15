"use client";

import { useEffect, useState } from "react";
import { Search, X } from "lucide-react";

import type { components } from "../api/openapi";

type SearchResult = components["schemas"]["UserSearchResult"];

interface PeopleSearchDialogProps {
  onClose: () => void;
  onSearch: (query: string) => Promise<SearchResult[]>;
  onSelect: (username: string) => void;
}

export function PeopleSearchDialog({ onClose, onSearch, onSelect }: PeopleSearchDialogProps) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const normalized = query.trim().replace(/^@/, "");
    if (normalized.length < 2) return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      void onSearch(normalized)
        .then((users) => { if (!cancelled) setResults(users); })
        .catch((err: unknown) => { if (!cancelled) setError(err instanceof Error ? err.message : "Search failed."); })
        .finally(() => { if (!cancelled) setLoading(false); });
    }, 250);
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [onSearch, query]);

  return (
    <div className="fixed inset-0 z-[100] flex items-start justify-center bg-black/70 p-4 pt-[12vh] backdrop-blur-sm" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose();
    }}>
      <section role="dialog" aria-modal="true" aria-labelledby="people-search-title" className="w-full max-w-xl overflow-hidden rounded-2xl border border-zinc-700 bg-zinc-900 shadow-2xl shadow-black/50">
        <header className="flex items-center gap-3 border-b border-zinc-800 px-5 py-4">
          <div className="min-w-0 flex-1">
            <h2 id="people-search-title" className="font-semibold">Find people</h2>
            <p className="mt-1 text-xs text-zinc-500">Search by unique username, like @asex.</p>
          </div>
          <button type="button" aria-label="Close people search" onClick={onClose} className="rounded-lg p-2 text-zinc-400 hover:bg-zinc-800 hover:text-white"><X className="h-4 w-4" /></button>
        </header>
        <div className="p-4">
          <label className="flex items-center gap-2 rounded-xl border border-zinc-700 bg-zinc-950 px-3 py-2.5 focus-within:border-indigo-500">
            <Search className="h-4 w-4 text-zinc-500" aria-hidden="true" />
            <input autoFocus value={query} onChange={(event) => {
              const value = event.target.value;
              setQuery(value);
              setResults([]);
              setError(null);
              setLoading(value.trim().replace(/^@/, "").length >= 2);
            }} placeholder="Search @username" aria-label="Search people by username" className="min-w-0 flex-1 bg-transparent text-sm text-zinc-100 outline-none placeholder:text-zinc-600" />
          </label>
          <div className="mt-3 max-h-[50vh] overflow-y-auto">
            {query.trim().replace(/^@/, "").length < 2 && <p className="px-2 py-8 text-center text-sm text-zinc-500">Type at least 2 characters.</p>}
            {loading && <p role="status" className="px-2 py-8 text-center text-sm text-zinc-400">Searching…</p>}
            {error && <p role="alert" className="px-2 py-6 text-center text-sm text-rose-300">{error}</p>}
            {!loading && !error && query.trim().replace(/^@/, "").length >= 2 && results.length === 0 && <p className="px-2 py-8 text-center text-sm text-zinc-500">No people found.</p>}
            <ul className="divide-y divide-zinc-800">
              {results.map((person) => (
                <li key={person.id}>
                  <button type="button" onClick={() => onSelect(person.username)} className="flex w-full items-center gap-3 rounded-lg px-2 py-3 text-left hover:bg-zinc-800/70 focus-visible:outline-2 focus-visible:outline-indigo-400">
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-indigo-900 text-sm font-semibold text-indigo-200">{person.username.slice(0, 2).toUpperCase()}</span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium text-zinc-100">{person.display_name}</span>
                      <span className="block truncate text-xs text-indigo-300">@{person.username}</span>
                    </span>
                    <span className="text-xs text-zinc-500">Mention</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>
    </div>
  );
}
