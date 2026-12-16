"use client";

import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { X } from "lucide-react";

interface AppDialogProps {
  title: string;
  description: string;
  label: string;
  placeholder: string;
  submitLabel: string;
  minLength: number;
  maxLength: number;
  passwordLabel?: string;
  onClose: () => void;
  onSubmit: (value: string, password?: string) => Promise<void>;
}

export function AppDialog({
  title,
  description,
  label,
  placeholder,
  submitLabel,
  minLength,
  maxLength,
  passwordLabel,
  onClose,
  onSubmit,
}: AppDialogProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [value, setValue] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const titleId = "app-dialog-title";
  const descriptionId = "app-dialog-description";

  useEffect(() => {
    const previouslyFocused = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    inputRef.current?.focus();

    return () => previouslyFocused?.focus();
  }, []);

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Escape" && !submitting) {
      event.preventDefault();
      onClose();
      return;
    }
    if (event.key !== "Tab") return;

    const focusable = dialogRef.current?.querySelectorAll<HTMLElement>(
      'button:not([disabled]), input:not([disabled])',
    );
    if (!focusable?.length) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = value.trim();
    if (trimmed.length < minLength) {
      setError(`Enter at least ${minLength} character${minLength === 1 ? "" : "s"}.`);
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      await onSubmit(trimmed, password || undefined);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
      inputRef.current?.focus();
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !submitting) onClose();
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
        onKeyDown={handleKeyDown}
        className="w-full max-w-md overflow-hidden rounded-2xl border border-zinc-700/80 bg-zinc-900 shadow-2xl shadow-black/50"
      >
        <div className="flex items-start gap-4 border-b border-zinc-800 px-6 py-5">
          <div className="min-w-0 flex-1">
            <h2 id={titleId} className="text-lg font-semibold text-zinc-50">{title}</h2>
            <p id={descriptionId} className="mt-1 text-sm leading-5 text-zinc-400">{description}</p>
          </div>
          <button
            type="button"
            aria-label="Close dialog"
            disabled={submitting}
            onClick={onClose}
            className="-mr-2 -mt-1 rounded-lg p-2 text-zinc-400 transition hover:bg-zinc-800 hover:text-zinc-100 focus-visible:outline-2 focus-visible:outline-indigo-400 disabled:opacity-50"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5 px-6 py-5">
          <div className="space-y-2">
            <label htmlFor="app-dialog-input" className="text-sm font-medium text-zinc-200">{label}</label>
            <input
              ref={inputRef}
              id="app-dialog-input"
              autoComplete="off"
              autoCapitalize="off"
              maxLength={maxLength}
              value={value}
              onChange={(event) => {
                setValue(event.target.value);
                setError(null);
              }}
              placeholder={placeholder}
              aria-invalid={Boolean(error)}
              aria-describedby={error ? "app-dialog-error" : descriptionId}
              className="w-full rounded-xl border border-zinc-700 bg-zinc-950 px-3.5 py-3 text-sm text-zinc-100 outline-none transition placeholder:text-zinc-600 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20"
            />
            {error ? (
              <p id="app-dialog-error" role="alert" className="text-sm text-rose-300">{error}</p>
            ) : (
              <p className="text-right text-xs text-zinc-500">{value.length}/{maxLength}</p>
            )}
          </div>

          {passwordLabel && (
            <div className="space-y-2">
              <label htmlFor="app-dialog-password" className="text-sm font-medium text-zinc-200">{passwordLabel}</label>
              <input
                id="app-dialog-password"
                type="password"
                autoComplete="current-password"
                maxLength={128}
                minLength={8}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="w-full rounded-xl border border-zinc-700 bg-zinc-950 px-3.5 py-3 text-sm text-zinc-100 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>
          )}

          <div className="flex justify-end gap-2">
            <button
              type="button"
              disabled={submitting}
              onClick={onClose}
              className="rounded-xl px-4 py-2.5 text-sm font-medium text-zinc-300 transition hover:bg-zinc-800 hover:text-white focus-visible:outline-2 focus-visible:outline-indigo-400 disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting || value.trim().length < minLength}
              className="rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-lg shadow-indigo-950/40 transition hover:bg-indigo-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-300 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitting ? "Working…" : submitLabel}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
