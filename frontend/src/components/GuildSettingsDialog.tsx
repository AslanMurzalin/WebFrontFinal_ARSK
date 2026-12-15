"use client";

import { useEffect, useState, type FormEvent } from "react";
import { X } from "lucide-react";

import type { components } from "../api/openapi";
import type { Guild, User } from "../api/client";

type GuildMember = components["schemas"]["GuildMember"];
type Settings = components["schemas"]["GuildSettingsUpdate"];
type EditableRole = "ADMIN" | "MODERATOR" | "MEMBER";

interface GuildSettingsDialogProps {
  guild: Guild;
  user: User;
  members: GuildMember[];
  onClose: () => void;
  onSave: (settings: Settings) => Promise<void>;
  onChangeRole: (userId: string, role: EditableRole) => Promise<void>;
  onRemoveMember: (userId: string) => Promise<void>;
}

const roleLabel: Record<string, string> = {
  OWNER: "Owner",
  ADMIN: "Admin",
  MODERATOR: "Moderator",
  MEMBER: "Member",
};

export function GuildSettingsDialog({
  guild,
  user,
  members,
  onClose,
  onSave,
  onChangeRole,
  onRemoveMember,
}: GuildSettingsDialogProps) {
  const [name, setName] = useState(guild.name);
  const [isPublic, setIsPublic] = useState(guild.is_public);
  const [memberLimit, setMemberLimit] = useState(guild.member_limit?.toString() ?? "");
  const [password, setPassword] = useState("");
  const [clearPassword, setClearPassword] = useState(false);
  const [saving, setSaving] = useState(false);
  const [busyUserId, setBusyUserId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const isOwner = guild.role === "OWNER";
  const canManageSettings = isOwner || guild.role === "ADMIN";

  useEffect(() => {
    const oldFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    return () => oldFocus?.focus();
  }, []);

  async function submitSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const parsedLimit = memberLimit.trim() ? Number(memberLimit) : null;
      if (parsedLimit !== null && (!Number.isInteger(parsedLimit) || parsedLimit < members.length || parsedLimit < 2)) {
        throw new Error(`Member limit must be at least ${members.length}.`);
      }
      const settings: Settings = {
        name: name.trim(),
        is_public: isPublic,
        clear_password: clearPassword,
        member_limit: parsedLimit,
        ...(password ? { password } : {}),
      };
      await onSave(settings);
      setPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save settings.");
    } finally {
      setSaving(false);
    }
  }

  async function runMemberAction(userId: string, action: () => Promise<void>) {
    setBusyUserId(userId);
    setError(null);
    try {
      await action();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update this member.");
    } finally {
      setBusyUserId(null);
    }
  }

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/70 p-3 backdrop-blur-sm" onMouseDown={(event) => {
      if (event.target === event.currentTarget && !saving && !busyUserId) onClose();
    }}>
      <section role="dialog" aria-modal="true" aria-labelledby="guild-settings-title" className="flex max-h-[90dvh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-zinc-700 bg-zinc-900 shadow-2xl shadow-black/50">
        <header className="flex items-center gap-3 border-b border-zinc-800 px-5 py-4">
          <div className="min-w-0 flex-1">
            <h2 id="guild-settings-title" className="text-lg font-semibold">Server settings</h2>
            <p className="truncate text-sm text-zinc-400">{guild.name}</p>
          </div>
          <button type="button" aria-label="Close server settings" onClick={onClose} className="rounded-lg p-2 text-zinc-400 hover:bg-zinc-800 hover:text-white focus-visible:outline-2 focus-visible:outline-indigo-400"><X className="h-4 w-4" /></button>
        </header>

        <div className="overflow-y-auto p-5">
          {canManageSettings && (
            <form onSubmit={submitSettings} className="space-y-4">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-300">General</h3>
              <label className="block space-y-1.5 text-sm text-zinc-300">
                <span>Server name</span>
                <input value={name} onChange={(event) => setName(event.target.value)} minLength={2} maxLength={64} required className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-zinc-100 focus:border-indigo-500 focus:outline-none" />
              </label>
              <label className="flex items-center justify-between rounded-lg border border-zinc-800 bg-zinc-950/60 p-3 text-sm">
                <span><span className="block font-medium">Public server</span><span className="text-xs text-zinc-500">Private servers require a password to join with an invite.</span></span>
                <input type="checkbox" checked={isPublic} onChange={(event) => { setIsPublic(event.target.checked); if (event.target.checked) { setPassword(""); setClearPassword(false); } }} aria-label="Public server" className="h-4 w-4 accent-indigo-500" />
              </label>
              <label className="block space-y-1.5 text-sm text-zinc-300">
                <span>{!isPublic && guild.has_password ? "Change join password" : "Join password"}</span>
                <input type="password" value={password} disabled={isPublic} onChange={(event) => { setPassword(event.target.value); setClearPassword(false); }} minLength={8} maxLength={128} placeholder={isPublic ? "Only available for private servers" : guild.has_password ? "Leave blank to keep current password" : "At least 8 characters"} className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-zinc-100 placeholder:text-zinc-600 focus:border-indigo-500 focus:outline-none disabled:cursor-not-allowed disabled:border-zinc-800 disabled:bg-zinc-900 disabled:text-zinc-500" />
                {isPublic && <span className="block text-xs text-zinc-500">Switch off “Public server” to set a password.</span>}
              </label>
              {!isPublic && guild.has_password && (
                <label className="flex items-center gap-2 text-sm text-zinc-400">
                  <input type="checkbox" checked={clearPassword} onChange={(event) => setClearPassword(event.target.checked)} className="accent-indigo-500" /> Remove join password
                </label>
              )}
              <label className="block space-y-1.5 text-sm text-zinc-300">
                <span>Member limit</span>
                <input type="number" min={members.length} max={100000} value={memberLimit} onChange={(event) => setMemberLimit(event.target.value)} placeholder="No limit" className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-zinc-100 focus:border-indigo-500 focus:outline-none" />
              </label>
              <div className="flex justify-end">
                <button type="submit" disabled={saving} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold hover:bg-indigo-500 disabled:opacity-50">{saving ? "Saving…" : "Save settings"}</button>
              </div>
            </form>
          )}

          <section className="mt-6 border-t border-zinc-800 pt-5">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-300">Members</h3>
              <span className="text-xs text-zinc-500">{members.length}{guild.member_limit ? ` / ${guild.member_limit}` : ""}</span>
            </div>
            <ul className="divide-y divide-zinc-800">
              {members.map((member) => {
                const isSelf = member.user_id === user.id;
                const targetCanBeManaged = !isSelf && member.role !== "OWNER" && (isOwner || (guild.role === "ADMIN" && member.role !== "ADMIN"));
                const canRemove = !isSelf && member.role !== "OWNER" && (isOwner || (guild.role === "ADMIN" && member.role !== "ADMIN") || (guild.role === "MODERATOR" && member.role === "MEMBER"));
                return (
                  <li key={member.user_id} className="flex items-center gap-3 py-3">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-indigo-900 text-xs font-bold text-indigo-200">{member.username.slice(0, 2).toUpperCase()}</div>
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-medium">{member.display_name}{isSelf ? " (you)" : ""}</div>
                      <div className="text-xs text-zinc-500">@{member.username} · {roleLabel[member.role] ?? member.role}</div>
                    </div>
                    {targetCanBeManaged && (
                      <select aria-label={`Role for ${member.username}`} value={member.role === "ADMIN" ? "ADMIN" : member.role} disabled={busyUserId === member.user_id} onChange={(event) => void runMemberAction(member.user_id, () => onChangeRole(member.user_id, event.target.value as EditableRole))} className="max-w-32 rounded-md border border-zinc-700 bg-zinc-950 px-2 py-1.5 text-xs">
                        {isOwner && <option value="ADMIN">Admin</option>}
                        <option value="MODERATOR">Moderator</option>
                        <option value="MEMBER">Member</option>
                      </select>
                    )}
                    {canRemove && (
                      <button type="button" disabled={busyUserId === member.user_id} onClick={() => void runMemberAction(member.user_id, () => onRemoveMember(member.user_id))} className="rounded-md border border-rose-900/70 px-2 py-1.5 text-xs text-rose-300 hover:bg-rose-950/50 disabled:opacity-50">Remove</button>
                    )}
                  </li>
                );
              })}
            </ul>
          </section>
          {error && <p role="alert" className="mt-4 rounded-lg border border-rose-900 bg-rose-950/40 p-3 text-sm text-rose-200">{error}</p>}
        </div>
      </section>
    </div>
  );
}
