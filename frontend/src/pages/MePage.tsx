import { useQuery } from "@tanstack/react-query";
import { Pencil } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { FeedbackStatus } from "../api/types";
import { avatarGradient, initials } from "../components/AppShell";
import { Segmented } from "../components/Controls";
import { CenterSpinner, ErrorAlert } from "../components/Feedback";
import { ResourceGrid } from "../components/ResourceCard";
import { careerTitle, langName, STATUS_LABEL } from "../lib/resource";
import { useProfile } from "../state/profile";

type Filter = FeedbackStatus | "rated" | "all";

function Row({ k, v }: { k: string; v: string | undefined | null }) {
  if (!v) return null;
  return (
    <div className="contents">
      <dt className="text-xs font-semibold uppercase tracking-wider text-text-3">{k}</dt>
      <dd className="text-sm text-text-2">{v}</dd>
    </div>
  );
}

export default function MePage() {
  const { profileId, profile } = useProfile();
  const options = useQuery({ queryKey: ["options"], queryFn: api.options, staleTime: Infinity });
  const feedback = useQuery({ queryKey: ["feedback", profileId], queryFn: () => api.feedback(profileId!), staleTime: 0 });
  const [filter, setFilter] = useState<Filter>("all");
  if (!profile) return <CenterSpinner />;
  const p = profile.profile;
  const rows = (feedback.data ?? []).filter((f) => filter === "all" || (filter === "rated" ? f.rating !== null : f.status === filter));
  const count = (f: Filter) => (feedback.data ?? []).filter((x) => (f === "rated" ? x.rating !== null : x.status === f)).length;

  return (
    <div className="flex flex-col gap-8">
      <header className="flex items-center gap-5">
        <span className="grid size-16 place-items-center rounded-3xl text-2xl font-extrabold text-white" style={{ background: avatarGradient(profile.id) }} aria-hidden>
          {initials(profile.display_name)}
        </span>
        <div>
          <p className="text-sm font-semibold text-brand">My learning</p>
          <h1 className="text-3xl font-extrabold tracking-tight">{profile.display_name}</h1>
        </div>
        <Link to="/onboarding" className="ml-auto inline-flex items-center gap-1.5 rounded-full bg-surface-2 px-4 py-2 text-sm font-semibold ring-1 ring-line hover:bg-surface-3">
          <Pencil className="size-4" aria-hidden /> Edit profile
        </Link>
      </header>

      <section className="rounded-3xl bg-surface-1 p-5 ring-1 ring-line sm:p-6" aria-label="Profile">
        <dl className="grid gap-x-6 gap-y-2.5 sm:grid-cols-[200px_1fr]">
          <Row k="University" v={p.university} />
          <Row k="Faculty / department" v={[p.faculty, p.department].filter(Boolean).join(" · ")} />
          <Row k="Programme" v={[p.degree_program, p.academic_year ? `year ${p.academic_year}` : null, p.semester ? `semester ${p.semester}` : null].filter(Boolean).join(" · ")} />
          <Row k="Completed courses" v={p.completed_courses?.join(", ")} />
          <Row k="Current courses" v={p.current_courses?.join(", ")} />
          <Row k="Interests" v={[...(p.academic_interests ?? []), ...(p.interests ?? [])].join(", ")} />
          <Row k="Skills" v={p.skills_have?.map((s) => `${s.name}${s.level ? ` (${s.level}/5)` : ""}`).join(", ")} />
          <Row k="Wants to learn" v={p.skills_want?.join(", ")} />
          <Row k="Career goals" v={p.career_goals?.map((g) => careerTitle(g, options.data?.careers)).join(", ")} />
          <Row k="Preferences" v={[p.languages?.map(langName).join("/"), p.weekly_hours ? `${p.weekly_hours} h/week` : null, p.preferred_level].filter(Boolean).join(" · ")} />
        </dl>
      </section>

      <section className="flex flex-col gap-4" aria-label="Feedback">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-bold tracking-tight">Your feedback</h2>
          <Segmented
            label="Filter feedback"
            size="sm"
            value={filter}
            onChange={setFilter}
            options={[
              { value: "all", label: `All ${feedback.data?.length ?? 0}` },
              ...(["accepted", "saved", "completed", "rejected"] as FeedbackStatus[]).map((s) => ({ value: s, label: `${STATUS_LABEL[s]} ${count(s)}` })),
              { value: "rated", label: `Rated ${count("rated")}` },
            ]}
          />
        </div>
        {feedback.isLoading && <CenterSpinner />}
        {feedback.error && <ErrorAlert error={feedback.error} />}
        {feedback.data && rows.length === 0 && (
          <p className="rounded-3xl bg-surface-1 p-10 text-center text-text-2 ring-1 ring-line">
            Nothing here yet. Mark recommendations as interested, saved, completed or not for me — the next ranking uses it.
          </p>
        )}
        {rows.length > 0 && (
          <ResourceGrid items={rows.map((f) => ({ resource: f.resource, score: 0, reasons: [`Updated ${new Date(f.updated_at).toLocaleString("en-GB")}`], signals: {}, skill_match: null }))} />
        )}
      </section>
    </div>
  );
}
