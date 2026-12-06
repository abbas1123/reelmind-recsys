import { Button, Input, Label, TextField } from "@heroui/react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2, UserPlus } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";
import { api } from "../api/client";
import type { User } from "../api/types";
import { avatarGradient, initials } from "../components/AppShell";
import { ErrorAlert, Notice } from "../components/Feedback";
import { useProfile } from "../state/profile";

const field = "h-12 rounded-full bg-surface-2 px-5 text-[15px] ring-1 ring-line focus:ring-2 focus:ring-brand";

export default function ProfilesPage() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { select, profileId } = useProfile();
  const [name, setName] = useState("");
  const users = useQuery({ queryKey: ["users"], queryFn: api.users, staleTime: 0 });
  const health = useQuery({ queryKey: ["health"], queryFn: api.health });

  const enter = (u: User) => {
    select(u.id);
    qc.setQueryData(["user", u.id], u);
    navigate(u.onboarding_done ? "/home" : "/onboarding");
  };
  const create = useMutation({ mutationFn: () => api.createUser(name.trim()), onSuccess: enter });
  const remove = useMutation({
    mutationFn: (id: number) => api.deleteUser(id),
    onSuccess: (_, id) => {
      if (id === profileId) select(null);
      qc.invalidateQueries({ queryKey: ["users"] });
    },
  });

  return (
    <div className="mx-auto flex max-w-5xl flex-col items-center gap-10 py-6 sm:py-10">
      <div className="text-center">
        <p className="text-sm font-semibold text-brand">Academic &amp; Career Recommendation System</p>
        <h1 className="mt-2 text-4xl font-extrabold tracking-tight sm:text-5xl">Plan what to learn next</h1>
        <p className="mx-auto mt-4 max-w-2xl text-base text-text-2">
          Electives, courses, books, papers, skills, technologies and career paths — ranked for your profile on this machine
          from real open educational data. Profiles are local: nothing leaves your computer.
        </p>
      </div>

      {health.data?.status === "degraded" && <Notice title="Models are not loaded">{health.data.detail}</Notice>}
      {users.error && <ErrorAlert error={users.error} onRetry={() => users.refetch()} />}

      {users.data && users.data.length > 0 && (
        <section aria-label="Existing profiles" className="flex flex-wrap justify-center gap-6 sm:gap-8">
          {users.data.map((u) => (
            <div key={u.id} className="group relative flex w-28 flex-col items-center gap-3 sm:w-36">
              <button type="button" onClick={() => enter(u)} data-testid="profile-tile" className="flex w-full flex-col items-center gap-3 outline-none">
                <span
                  className={`grid aspect-square w-full place-items-center rounded-3xl text-3xl font-extrabold text-white shadow-xl shadow-black/40 ring-offset-4 ring-offset-bg transition duration-300 group-hover:scale-105 group-hover:ring-4 group-hover:ring-white sm:text-4xl ${
                    u.id === profileId ? "ring-2 ring-white/70" : ""
                  }`}
                  style={{ background: avatarGradient(u.id) }}
                  aria-hidden
                >
                  {initials(u.display_name)}
                </span>
                <span className="w-full truncate text-center text-sm font-semibold text-text-2 group-hover:text-text">{u.display_name}</span>
                <span className="-mt-2 text-xs text-text-3">
                  {u.onboarding_done ? `${u.profile.department ?? "Profile ready"} · ${u.n_feedback} feedback` : "Onboarding not finished"}
                </span>
              </button>
              <button
                type="button"
                onClick={() => {
                  if (window.confirm(`Delete the local profile “${u.display_name}” and its feedback?`)) remove.mutate(u.id);
                }}
                className="absolute right-1 top-1 rounded-full bg-black/50 p-1.5 text-white opacity-0 transition group-hover:opacity-100 focus-visible:opacity-100"
                aria-label={`Delete ${u.display_name}`}
              >
                <Trash2 className="size-3.5" />
              </button>
            </div>
          ))}
        </section>
      )}

      <form
        className="flex w-full max-w-lg flex-col gap-5 rounded-3xl bg-surface-1 p-6 ring-1 ring-line sm:p-8"
        onSubmit={(e) => {
          e.preventDefault();
          if (name.trim()) create.mutate();
        }}
      >
        <div className="flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-2xl bg-brand text-white" aria-hidden>
            <UserPlus className="size-5" />
          </span>
          <div>
            <h2 className="text-lg font-bold">New student profile</h2>
            <p className="text-sm text-text-3">Then answer a short onboarding: studies, interests, skills, goals.</p>
          </div>
        </div>
        <TextField value={name} onChange={setName} aria-label="Profile name" className="flex flex-col gap-2">
          <Label className="text-xs font-semibold uppercase tracking-wider text-text-3">Display name</Label>
          <Input placeholder="e.g. Aysel" data-testid="new-profile-name" maxLength={80} className={field} />
        </TextField>
        <Button type="submit" variant="primary" size="lg" isDisabled={!name.trim() || create.isPending} data-testid="create-profile" className="rounded-full">
          Create profile
        </Button>
        {create.error && <p className="text-sm text-[#ff5a6e]">{(create.error as Error).message}</p>}
      </form>
    </div>
  );
}
