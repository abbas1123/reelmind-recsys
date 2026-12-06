import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Building2, Pencil } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { ResourceType } from "../api/types";
import { CenterSpinner, ErrorAlert, Notice } from "../components/Feedback";
import { ResourceGrid } from "../components/ResourceCard";
import { TYPE_META } from "../lib/resource";
import { useProfile } from "../state/profile";

export default function DashboardPage() {
  const { profile, profileId } = useProfile();
  const dash = useQuery({ queryKey: ["recs", "dashboard", profileId], queryFn: () => api.dashboard(profileId!, 6), enabled: profileId !== null });
  const [more, setMore] = useState<ResourceType | null>(null);
  const extra = useQuery({
    queryKey: ["recs", "type", profileId, more],
    queryFn: () => api.recommendations(profileId!, { type: more, k: 24 }),
    enabled: profileId !== null && more !== null,
  });

  if (dash.isLoading || !profile) return <CenterSpinner label="Ranking resources for your profile" />;
  if (dash.error) return <ErrorAlert error={dash.error} onRetry={() => dash.refetch()} />;
  const p = profile.profile;
  const summary = [p.degree_program || p.department, p.semester ? `semester ${p.semester}` : null, p.university].filter(Boolean).join(" · ");

  return (
    <div className="flex flex-col gap-10">
      <header className="flex flex-col gap-4 rounded-3xl bg-brand p-6 text-white sm:p-8">
        <p className="text-sm font-semibold text-white/80">Your dashboard</p>
        <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Hi {profile.display_name}</h1>
        <p className="max-w-3xl text-white/85">
          {summary || "Complete your profile for better recommendations."}
          {(p.interests?.length ?? 0) > 0 && <> · interested in {p.interests!.slice(0, 4).join(", ")}</>}
        </p>
        <div className="flex flex-wrap gap-2">
          <Link to="/onboarding" className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-4 py-2 text-sm font-semibold hover:bg-white/25">
            <Pencil className="size-4" aria-hidden /> Edit profile
          </Link>
          <Link to="/roadmap" className="inline-flex items-center gap-1.5 rounded-full bg-white px-4 py-2 text-sm font-semibold text-black">
            Build my roadmap <ArrowRight className="size-4" aria-hidden />
          </Link>
        </div>
      </header>

      <Notice title="How these are ranked">
        Each list blends similarity to your profile (multilingual embeddings), overlap with your interests and wanted skills, your
        feedback (interested / saved / completed / not for me / ratings) and each source&apos;s own popularity signal. Online-course
        suggestions also use collaborative filtering trained on real MOOCCubeX enrolments. Your feedback changes the next ranking.
      </Notice>

      {dash.data!.sections.map((s) => {
        const meta = TYPE_META[s.type];
        const Icon = meta.icon;
        const expanded = more === s.type;
        return (
          <section key={s.type} className="flex flex-col gap-4" aria-label={s.title} data-testid={`section-${s.type}`}>
            <header className="flex flex-wrap items-end justify-between gap-2">
              <h2 className="flex items-center gap-2.5 text-xl font-bold tracking-tight">
                <span className="grid size-8 place-items-center rounded-xl" style={{ background: `${meta.color}22`, color: meta.color }}>
                  <Icon className="size-4.5" aria-hidden />
                </span>
                {s.title}
              </h2>
              {s.status === "ok" && (
                <button type="button" onClick={() => setMore(expanded ? null : s.type)} className="text-sm font-semibold text-brand hover:underline">
                  {expanded ? "Show fewer" : "Show more"}
                </button>
              )}
            </header>
            {s.status === "awaiting_official_data" ? (
              <div className="flex flex-col items-start gap-3 rounded-2xl border border-dashed border-line-strong p-5" data-testid="awaiting-official-data">
                <p className="flex items-center gap-2 text-sm font-semibold">
                  <Building2 className="size-4 text-gold" aria-hidden /> Awaiting official data
                </p>
                <p className="max-w-3xl text-sm text-text-2">
                  No official elective catalogue has been imported for your university, so no electives are shown — the system never
                  invents courses. An administrator can import the catalogue (CSV/Excel) and electives will appear here.
                </p>
                <Link to="/university" className="text-sm font-semibold text-brand hover:underline">
                  Import a university catalogue →
                </Link>
              </div>
            ) : s.status === "unavailable" ? (
              <p className="text-sm text-text-3">This source is not loaded.</p>
            ) : expanded && extra.data ? (
              <ResourceGrid items={extra.data} />
            ) : s.items.length ? (
              <ResourceGrid items={s.items} />
            ) : (
              <p className="text-sm text-text-3">No matches yet — add interests or skills to your profile.</p>
            )}
          </section>
        );
      })}
    </div>
  );
}
