import { useQuery } from "@tanstack/react-query";
import { ExternalLink, FileBadge, GitBranch, ShieldCheck } from "lucide-react";
import { useEffect, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { Resource } from "../api/types";
import { CenterSpinner, ErrorAlert, Notice } from "../components/Feedback";
import { FeedbackBar, ResourceGrid, ResourceMeta, TypeChip } from "../components/ResourceCard";
import { resourceHref } from "../lib/resource";
import { useProfile } from "../state/profile";

function Block({ title, icon, children }: { title: string; icon?: ReactNode; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3 rounded-3xl bg-surface-1 p-5 ring-1 ring-line sm:p-6" aria-label={title}>
      <h2 className="flex items-center gap-2 text-base font-bold">
        {icon}
        {title}
      </h2>
      {children}
    </section>
  );
}

const EXTRA_LABEL: Record<string, string> = {
  course_numbers: "Course number",
  mit_departments: "MIT department",
  semester: "Semester taught",
  levels: "Levels",
  course_features: "Materials",
  fields_zh: "Discipline (original label)",
  field_source: "Discipline label source",
  concepts: "Linked concepts",
  chapters: "Chapters",
  schools: "Offered by",
  n_videos: "Videos",
  n_exercises: "Exercises",
  prerequisites_text: "Stated prerequisites",
  edition_count: "Editions",
  isbn: "ISBN",
  pages_median: "Pages (median of editions)",
  ratings_average: "Open Library reader rating (avg)",
  ratings_count: "Open Library ratings",
  venue: "Venue",
  doi: "DOI",
  open_access: "Open access",
  oa_url: "Open-access copy",
  soc_code: "O*NET-SOC code",
  job_zone: "Job zone (preparation level)",
  job_zone_name: "Preparation needed",
  core_tasks: "Core tasks",
  technologies: "Technologies used",
  example_occupations: "Used by occupations",
  n_occupations: "Occupations listing it",
  hot_technology: "O*NET Hot Technology",
  in_demand: "In demand",
  element_kind: "O*NET element type",
  credits: "Credits",
  course_code: "Course code",
  learning_outcomes: "Learning outcomes",
  availability_status: "Availability",
  attribution: "Attribution",
};

function ExtraValue({ v }: { v: unknown }) {
  if (Array.isArray(v)) return <span>{v.slice(0, 20).map(String).join(" · ")}</span>;
  if (typeof v === "boolean") return <span>{v ? "Yes" : "No"}</span>;
  if (typeof v === "number") return <span className="tabular">{v.toLocaleString()}</span>;
  return <span>{String(v)}</span>;
}

function Details({ r }: { r: Resource }) {
  const rows = Object.entries(r.extra).filter(([k, v]) => EXTRA_LABEL[k] && v !== null && v !== "" && !(Array.isArray(v) && v.length === 0));
  if (!rows.length) return null;
  return (
    <Block title="Details from the source">
      <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-[180px_1fr]">
        {rows.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-xs font-semibold uppercase tracking-wider text-text-3">{EXTRA_LABEL[k]}</dt>
            <dd className="text-sm text-text-2">
              <ExtraValue v={v} />
            </dd>
          </div>
        ))}
      </dl>
    </Block>
  );
}

export default function ResourcePage() {
  const [params] = useSearchParams();
  const id = params.get("id") ?? "";
  const { profileId } = useProfile();
  const res = useQuery({ queryKey: ["resource", id, profileId], queryFn: () => api.resource(id, profileId), enabled: !!id });
  const similar = useQuery({ queryKey: ["similar", id], queryFn: () => api.similar(id, 8), enabled: !!id });
  const isCourse = res.data && ["mooc_course", "ocw_course", "university_course"].includes(res.data.resource_type);
  const isSkill = res.data && ["skill", "technology"].includes(res.data.resource_type);
  const prereq = useQuery({ queryKey: ["prereq", id], queryFn: () => api.prerequisites(id), enabled: !!isCourse });
  const paths = useQuery({ queryKey: ["paths", id, profileId], queryFn: () => api.learningPaths(id, profileId), enabled: !!isSkill });

  useEffect(() => {
    if (profileId && id) api.logEvent(profileId, "view", id).catch(() => undefined);
  }, [profileId, id]);

  if (!id) return <Notice title="No resource selected">Open a resource from the dashboard or the explore page.</Notice>;
  if (res.isLoading) return <CenterSpinner label="Loading resource" />;
  if (res.error || !res.data) return <ErrorAlert error={res.error ?? "Not found"} />;
  const r = res.data;
  const pv = r.provenance;
  const external = r.resource_type === "ocw_course" || r.resource_type === "mooc_course";

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6">
      <header className="flex flex-col gap-4">
        <TypeChip type={r.resource_type} />
        <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl" data-testid="resource-heading">
          {r.title}
        </h1>
        <ResourceMeta r={r} />
        <div className="flex flex-wrap gap-1.5">
          {[...r.departments, ...r.subjects.slice(0, 8)].map((s, i) => (
            <span key={`${s}-${i}`} className="rounded-full bg-surface-2 px-3 py-1 text-xs text-text-2 ring-1 ring-line">
              {s}
            </span>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <FeedbackBar resource={r} />
          {r.url && (
            <a
              href={r.url}
              target="_blank"
              rel="noreferrer noopener"
              onClick={() => profileId && api.logEvent(profileId, "open_link", r.resource_id).catch(() => undefined)}
              className="inline-flex h-8 items-center gap-1.5 rounded-full bg-surface-2 px-3 text-xs font-semibold ring-1 ring-line hover:bg-surface-3"
            >
              <ExternalLink className="size-3.5" aria-hidden /> Open at source
            </a>
          )}
        </div>
      </header>

      {external && (
        <Notice title="External learning material">
          This is {r.resource_type === "ocw_course" ? "an MIT OpenCourseWare course" : "a MOOCCubeX (XuetangX) online course"}, not an elective of your
          university. Check with your faculty whether it can be recognised for credit.
        </Notice>
      )}

      {r.description && (
        <Block title="Description">
          <p className="whitespace-pre-line text-sm leading-relaxed text-text-2">{r.description}</p>
        </Block>
      )}

      {r.technologies.length > 0 && (
        <Block title="Technologies mentioned">
          <p className="text-sm text-text-2">{r.technologies.join(" · ")}</p>
          <p className="text-xs text-text-3">Detected by documented keyword rules on the title, topics and description.</p>
        </Block>
      )}

      <Details r={r} />

      {isCourse && prereq.data && (prereq.data.from_graph.length > 0 || prereq.data.from_text.length > 0 || prereq.data.text) && (
        <Block title="Prerequisites" icon={<GitBranch className="size-4 text-brand" aria-hidden />}>
          {prereq.data.text && <p className="text-sm text-text-2">Stated by the source: “{prereq.data.text}”</p>}
          <ul className="flex flex-col gap-2">
            {[...prereq.data.from_graph, ...prereq.data.from_text].map((e) => (
              <li key={e.resource_id} className="flex flex-col rounded-2xl bg-surface-2 px-4 py-2.5 ring-1 ring-line">
                <Link to={resourceHref(e.resource_id)} className="text-sm font-semibold hover:underline">
                  {e.resource.title}
                </Link>
                <span className="text-xs text-text-3">{e.reason}</span>
              </li>
            ))}
          </ul>
          {prereq.data.from_graph.length > 0 && (
            <p className="text-xs text-text-3">Graph prerequisites come from human-annotated concept prerequisite pairs in MOOCCubeX.</p>
          )}
        </Block>
      )}

      {isSkill && paths.data && paths.data.items.length > 0 && (
        <Block title={`Where to learn ${r.title}`}>
          <ResourceGrid items={paths.data.items} />
        </Block>
      )}

      <Block title="Provenance and licence" icon={<ShieldCheck className="size-4 text-brand" aria-hidden />}>
        <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[160px_1fr]" data-testid="provenance">
          <dt className="text-text-3">Source</dt>
          <dd>{r.source_label}</dd>
          <dt className="text-text-3">Original id</dt>
          <dd className="break-all font-mono text-xs">{pv?.source_id}</dd>
          <dt className="text-text-3">Licence</dt>
          <dd className="flex items-center gap-1.5">
            <FileBadge className="size-4 text-text-3" aria-hidden /> {r.license ?? pv?.license ?? "—"}
          </dd>
          <dt className="text-text-3">Data version</dt>
          <dd>{pv?.data_version ?? "—"}</dd>
          <dt className="text-text-3">Imported</dt>
          <dd>{pv?.imported_at ? new Date(pv.imported_at).toLocaleString("en-GB") : "—"}</dd>
          {pv?.source_url && (
            <>
              <dt className="text-text-3">Source URL</dt>
              <dd className="break-all">
                <a href={pv.source_url} target="_blank" rel="noreferrer noopener" className="text-brand hover:underline">
                  {pv.source_url}
                </a>
              </dd>
            </>
          )}
          {pv && pv.transformations.length > 0 && (
            <>
              <dt className="text-text-3">Transformations</dt>
              <dd>
                <ul className="list-inside list-disc text-text-2">
                  {pv.transformations.map((t) => (
                    <li key={t}>{t}</li>
                  ))}
                </ul>
              </dd>
            </>
          )}
        </dl>
      </Block>

      {similar.data && similar.data.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="text-xl font-bold tracking-tight">Similar resources</h2>
          <ResourceGrid items={similar.data} showFeedback={false} />
        </section>
      )}
    </div>
  );
}
