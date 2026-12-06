import { useQuery } from "@tanstack/react-query";
import { BookOpen, GitBranch, Info } from "lucide-react";
import { useState } from "react";
import { Link, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { RoadmapEntry } from "../api/types";
import { CenterSpinner, ErrorAlert, Notice } from "../components/Feedback";
import { TypeChip } from "../components/ResourceCard";
import { careerTitle, resourceHref } from "../lib/resource";
import { useProfile } from "../state/profile";

function Entry({ e, titles }: { e: RoadmapEntry; titles: Record<string, string> }) {
  return (
    <li className="flex flex-col gap-1.5 rounded-2xl bg-surface-2 p-3 ring-1 ring-line" data-testid="roadmap-entry">
      <TypeChip type={e.resource.resource_type} />
      <Link to={resourceHref(e.resource_id)} className="text-sm font-semibold leading-snug hover:underline">
        {e.resource.title}
      </Link>
      <p className="text-xs text-text-3">
        {e.resource.source_label}
        {e.resource.level && ` · ${e.resource.level}`}
      </p>
      {e.covers.length > 0 && <p className="text-xs text-text-2">Covers: {e.covers.join(", ")}</p>}
      {e.after && e.after.length > 0 && (
        <p className="flex items-center gap-1 text-xs text-text-3">
          <GitBranch className="size-3" aria-hidden /> after {e.after.map((a) => titles[a] ?? a).join(", ")}
        </p>
      )}
    </li>
  );
}

export default function RoadmapPage() {
  const { profile, profileId } = useProfile();
  const [params] = useSearchParams();
  const options = useQuery({ queryKey: ["options"], queryFn: api.options, staleTime: Infinity });
  const goals = profile?.profile.career_goals ?? [];
  const [career, setCareer] = useState<string | null>(params.get("career") ?? goals[0] ?? null);
  const [semesters, setSemesters] = useState(4);
  const [hours, setHours] = useState<number>(profile?.profile.weekly_hours ?? 12);
  const plan = useQuery({
    queryKey: ["recs", "roadmap", profileId, career, semesters, hours],
    queryFn: () => api.roadmap(profileId!, { career, semesters, weekly_hours: hours }),
    enabled: profileId !== null,
    retry: false,
  });
  const careerOptions = Array.from(new Set([...(career ? [career] : []), ...goals]));
  const titles: Record<string, string> = {};
  plan.data?.semesters.forEach((s) => s.courses.forEach((c) => (titles[c.resource_id] = c.resource.title)));

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-2">
        <p className="text-sm font-semibold text-brand">Roadmap</p>
        <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Your semester-by-semester plan</h1>
        <p className="max-w-3xl text-text-2">
          Built from your skill gap: resources that teach each missing skill are ordered by evidence-based prerequisites (MOOCCubeX
          concept graph), then level, then importance, and packed by your weekly hours.
        </p>
      </header>

      <div className="flex flex-wrap items-end gap-4 rounded-3xl bg-surface-1 p-5 ring-1 ring-line">
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-semibold uppercase tracking-wider text-text-3">Target career</span>
          <select value={career ?? ""} onChange={(e) => setCareer(e.target.value || null)} className="h-10 min-w-56 rounded-full bg-surface-2 px-4 text-sm ring-1 ring-line">
            <option value="">None — use skills I want</option>
            {careerOptions.map((c) => (
              <option key={c} value={c}>
                {careerTitle(c, options.data?.careers)}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-semibold uppercase tracking-wider text-text-3">Semesters: {semesters}</span>
          <input type="range" min={1} max={8} value={semesters} onChange={(e) => setSemesters(Number(e.target.value))} className="accent-[var(--accent-fill)]" />
        </label>
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-semibold uppercase tracking-wider text-text-3">Weekly hours: {hours}</span>
          <input type="range" min={2} max={40} value={hours} onChange={(e) => setHours(Number(e.target.value))} className="accent-[var(--accent-fill)]" />
        </label>
        <Link to="/careers" className="ml-auto text-sm font-semibold text-brand hover:underline">
          Explore other careers →
        </Link>
      </div>

      {plan.isLoading && <CenterSpinner label="Planning" />}
      {plan.error && <ErrorAlert error={plan.error} />}
      {plan.data && (
        <>
          <Notice title="Planning assumptions">
            {plan.data.assumptions.courses_per_semester} course(s) per semester = ⌊{plan.data.assumptions.weekly_hours} h ÷{" "}
            {plan.data.assumptions.hours_per_course_week} h per course⌋ plus one book. Basis: {plan.data.basis}.{" "}
            {!plan.data.assumptions.official_electives_available && "No official university catalogue is imported, so the plan uses external courses only. "}
            {plan.data.note}
          </Notice>
          <ol className="grid gap-4 lg:grid-cols-2 2xl:grid-cols-4" data-testid="roadmap">
            {plan.data.semesters.map((s) => (
              <li key={s.semester} className="flex flex-col gap-3 rounded-3xl bg-surface-1 p-5 ring-1 ring-line">
                <h2 className="text-lg font-bold">Semester {s.semester}</h2>
                {s.skills.length > 0 && <p className="text-xs text-text-3">Builds: {s.skills.join(", ")}</p>}
                <ul className="flex flex-col gap-2">
                  {s.courses.map((c) => (
                    <Entry key={c.resource_id} e={c} titles={titles} />
                  ))}
                </ul>
                {s.reading && (
                  <div className="flex flex-col gap-1 border-t border-line pt-3">
                    <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-text-3">
                      <BookOpen className="size-3.5" aria-hidden /> Reading
                    </p>
                    <Link to={resourceHref(s.reading.resource_id)} className="text-sm font-semibold hover:underline">
                      {s.reading.resource.title}
                    </Link>
                    <p className="text-xs text-text-3">Covers: {s.reading.covers.join(", ")}</p>
                  </div>
                )}
                {!s.courses.length && !s.reading && <p className="text-sm text-text-3">Free semester — nothing left to schedule.</p>}
              </li>
            ))}
          </ol>
          {plan.data.uncovered_targets.length > 0 && (
            <p className="flex items-start gap-2 text-sm text-text-3">
              <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
              Not covered within these semesters: {plan.data.uncovered_targets.join(", ")}.
            </p>
          )}
          {plan.data.later.length > 0 && (
            <section className="flex flex-col gap-3">
              <h2 className="text-xl font-bold tracking-tight">Long-term: after these semesters</h2>
              <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
                {plan.data.later.map((e) => (
                  <Entry key={e.resource_id} e={e} titles={titles} />
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </div>
  );
}
