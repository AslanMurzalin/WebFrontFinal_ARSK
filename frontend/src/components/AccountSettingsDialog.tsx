"use client";

import { useState, type FormEvent } from "react";
import { X } from "lucide-react";

import type { components } from "../api/openapi";
import type { User } from "../api/client";

type UpdateProfile = components["schemas"]["UpdateProfileRequest"];

interface AccountSettingsDialogProps {
  user: User;
  onClose: () => void;
  onSave: (profile: UpdateProfile) => Promise<void>;
}

export function AccountSettingsDialog({ user, onClose, onSave }: AccountSettingsDialogProps) {
  const [username, setUsername] = useState(user.username);
  const [displayName, setDisplayName] = useState(user.display_name);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalizedUsername = username.trim().replace(/^@/, "").toLowerCase();
    if (!/^[a-z0-9_.]{3,32}$/.test(normalizedUsername)) {
      setError("Username must be 3–32 characters: lowercase letters, numbers, dots, or underscores.");
      return;
    }
    if (Boolean(currentPassword) !== Boolean(newPassword)) {
      setError("Enter both your current and new password.");
      return;
    }
    if (newPassword && newPassword !== confirmPassword) {
      setError("The new passwords do not match.");
      return;
    }

    setSaving(true);
    setError(null);
    try {
      await onSave({
        username: normalizedUsername,
        display_name: displayName.trim(),
        ...(currentPassword && newPassword ? { current_password: currentPassword, new_password: newPassword } : {}),
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update account settings.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/70 p-3 backdrop-blur-sm" onMouseDown={(event) => {
      if (event.target === event.currentTarget && !saving) onClose();
    }}>
      <section role="dialog" aria-modal="true" aria-labelledby="account-settings-title" className="max-h-[90dvh] w-full max-w-lg overflow-y-auto rounded-2xl border border-zinc-700 bg-zinc-900 shadow-2xl shadow-black/50">
        <header className="flex items-start gap-3 border-b border-zinc-800 px-5 py-4">
          <div className="min-w-0 flex-1">
            <h2 id="account-settings-title" className="text-lg font-semibold">Account settings</h2>
            <p className="mt-1 text-sm text-zinc-400">Your unique username helps people find and mention you.</p>
          </div>
          <button type="button" aria-label="Close account settings" onClick={onClose} className="rounded-lg p-2 text-zinc-400 hover:bg-zinc-800 hover:text-white focus-visible:outline-2 focus-visible:outline-indigo-400"><X className="h-4 w-4" /></button>
        </header>
        <form onSubmit={submit} className="space-y-5 p-5">
          <div className="space-y-4">
            <label className="block space-y-1.5 text-sm text-zinc-300">
              <span>Unique username</span>
              <div className="flex items-center rounded-lg border border-zinc-700 bg-zinc-950 px-3 focus-within:border-indigo-500">
                <span className="text-zinc-500">@</span>
                <input value={username} onChange={(event) => setUsername(event.target.value)} minLength={3} maxLength={32} required autoComplete="username" className="w-full bg-transparent px-2 py-2 text-zinc-100 outline-none" />
              </div>
              <span className="block text-xs text-zinc-500">3–32 lowercase letters, numbers, dots, or underscores.</span>
            </label>
            <label className="block space-y-1.5 text-sm text-zinc-300">
              <span>Display name</span>
              <input value={displayName} onChange={(event) => setDisplayName(event.target.value)} minLength={1} maxLength={64} required autoComplete="name" className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-zinc-100 focus:border-indigo-500 focus:outline-none" />
            </label>
          </div>
          <section className="space-y-3 border-t border-zinc-800 pt-4">
            <div>
              <h3 className="text-sm font-semibold text-zinc-200">Change password</h3>
              <p className="mt-1 text-xs text-zinc-500">Other sessions must sign in again when their access token expires.</p>
            </div>
            <input type="password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} minLength={8} maxLength={128} autoComplete="current-password" placeholder="Current password" aria-label="Current password" className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 focus:border-indigo-500 focus:outline-none" />
            <input type="password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} minLength={8} maxLength={128} autoComplete="new-password" placeholder="New password (at least 8 characters)" aria-label="New password" className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 focus:border-indigo-500 focus:outline-none" />
            <input type="password" value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} minLength={8} maxLength={128} autoComplete="new-password" placeholder="Confirm new password" aria-label="Confirm new password" className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 focus:border-indigo-500 focus:outline-none" />
          </section>
          {error && <p role="alert" className="rounded-lg border border-rose-900 bg-rose-950/40 p-3 text-sm text-rose-200">{error}</p>}
          <div className="flex justify-end gap-2">
            <button type="button" onClick={onClose} disabled={saving} className="rounded-lg px-4 py-2 text-sm text-zinc-300 hover:bg-zinc-800 disabled:opacity-50">Cancel</button>
            <button type="submit" disabled={saving} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50">{saving ? "Saving…" : "Save account"}</button>
          </div>
        </form>
      </section>
    </div>
  );
}
