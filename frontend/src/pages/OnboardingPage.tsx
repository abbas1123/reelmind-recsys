import { Button } from "@heroui/react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronLeft, ChevronRight, X } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { useNavigate } from "react-router";
import { api } from "../api/client";
import type { Profile, SkillLevel } from "../api/types";
import { CenterSpinner, ErrorAlert } from "../components/Feedback";
import { TagInput } from "../components/TagInput";
import { careerTitle, langName } from "../lib/resource";
import { useProfile } from "../state/profile";

const STEPS = ["Academic background", "Interests", "Skills", "Career goals", "Learning preferences"] as const;
const LEVELS = ["Beginner", "Basic", "Intermediate", "Advanced", "Expert"];
const FORMAT_LABEL: Record<string, string> = {
  ocw_course: "University-style courses (lectures, notes)",
  mooc_course: "Online video courses",
  university_course: "My university's electives",
  book: "Books",
  paper: "Research papers",
};

const input = "h-11 w-full rounded-full bg-surface-2 px-4 text-sm outline-none ring-1 ring-line placeholder:text-text-3 focus:ring-2 focus:ring-brand";
const labelCls = "text-xs font-semibold uppercase tracking-wider text-text-3";

function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="flex flex-col gap-2">
      <span className={labelCls}>{label}</span>
      {children}
      {hint && <span className="text-xs text-text-3">{hint}</span>}
    </label>
  );
}

export default function OnboardingPage() {
  const { profile: user, profileId } = useProfile();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const options = useQuery({ queryKey: ["options"], queryFn: api.options, staleTime: Infinity });
  const [step, setStep] = useState(0);
  const [p, setP] = useState<Profile>({});
  const [skillName, setSkillName] = useState("");
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    if (user && !loaded) {
      setP({ weekly_hours: 10, ...user.profile });
      setLoaded(true);
    }
  }, [user, loaded]);

  const save = useMutation({
    mutationFn: (complete: boolean) => api.saveProfile(profileId!, p, complete),
    onSuccess: (u, complete) => {
      qc.setQueryData(["user", profileId], u);
      qc.invalidateQueries({ queryKey: ["recs"] });
      if (complete) navigate("/home");
    },
  });

  if (!user || options.isLoading) return <CenterSpinner label="Loading onboarding" />;
  if (options.error) return <ErrorAlert error={options.error} onRetry={() => options.refetch()} />;
  const o = options.data!;
  const set = <K extends keyof Profile>(k: K, v: Profile[K]) => setP((x) => ({ ...x, [k]: v }));
  const skills = p.skills_have ?? [];
  const addSkill = (name: string) => {
    const n = name.trim();
    if (!n || skills.some((s) => s.name.toLowerCase() === n.toLowerCase())) return;
    set("skills_have", [...skills, { name: n, level: 3 }]);
    setSkillName("");
  };
  const careerIds = o.careers.map((c) => c.split("|", 1)[0]);
  const last = step === STEPS.length - 1;

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-8 py-4">
      <header className="flex flex-col gap-3">
        <p className="text-sm font-semibold text-brand">Onboarding · step {step + 1} of {STEPS.length}</p>
        <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">{STEPS[step]}</h1>
        <ol className="grid grid-cols-5 gap-2" aria-label="Progress">
          {STEPS.map((s, i) => (
            <li key={s}>
              <button
                type="button"
                onClick={() => setStep(i)}
                aria-current={i === step ? "step" : undefined}
                className={`h-1.5 w-full rounded-full ${i <= step ? "bg-brand" : "bg-surface-3"}`}
                aria-label={`Go to step ${i + 1}: ${s}`}
              />
            </li>
          ))}
        </ol>
      </header>

      <section className="flex flex-col gap-6 rounded-3xl bg-surface-1 p-6 ring-1 ring-line sm:p-8">
        {step === 0 && (
          <>
            <div className="grid gap-5 sm:grid-cols-2">
              <Field label="University">
                <input className={input} value={p.university ?? ""} onChange={(e) => set("university", e.target.value)} placeholder="e.g. your university" data-testid="ob-university" />
              </Field>
              <Field label="Faculty">
                <input className={input} value={p.faculty ?? ""} onChange={(e) => set("faculty", e.target.value)} />
              </Field>
              <Field label="Department" hint="Used as a soft preference, not a hard filter.">
                <select className={input} value={p.department ?? ""} onChange={(e) => set("department", e.target.value || null)} data-testid="ob-department">
                  <option value="">Choose…</option>
                  {o.departments.map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Degree programme">
                <input className={input} value={p.degree_program ?? ""} onChange={(e) => set("degree_program", e.target.value)} placeholder="e.g. BSc Information Technology" />
              </Field>
              <Field label="Academic year">
                <select className={input} value={p.academic_year ?? ""} onChange={(e) => set("academic_year", e.target.value ? Number(e.target.value) : null)}>
                  <option value="">—</option>
                  {[1, 2, 3, 4, 5, 6].map((y) => (
                    <option key={y} value={y}>
                      Year {y}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Current semester">
                <select className={input} value={p.semester ?? ""} onChange={(e) => set("semester", e.target.value ? Number(e.target.value) : null)} data-testid="ob-semester">
                  <option value="">—</option>
                  {Array.from({ length: 12 }, (_, i) => i + 1).map((s) => (
                    <option key={s} value={s}>
                      Semester {s}
                    </option>
                  ))}
                </select>
              </Field>
            </div>
            <TagInput label="Completed courses" value={p.completed_courses ?? []} onChange={(v) => set("completed_courses", v)} placeholder="Type a course name and press Enter" />
            <TagInput label="Current courses" value={p.current_courses ?? []} onChange={(v) => set("current_courses", v)} placeholder="Type a course name and press Enter" />
            <TagInput label="Academic interests" value={p.academic_interests ?? []} onChange={(v) => set("academic_interests", v)} suggestions={o.interests} />
          </>
        )}

        {step === 1 && (
          <>
            <p className="text-sm text-text-2">Pick topics you enjoy or add your own. Suggestions come from MIT OCW topics and OpenAlex subfields.</p>
            <TagInput label="Interests" value={p.interests ?? []} onChange={(v) => set("interests", v)} suggestions={o.interests} testId="ob-interests" />
          </>
        )}

        {step === 2 && (
          <>
            <div className="flex flex-col gap-2">
              <span className={labelCls}>Skills you have (with level)</span>
              <div className="flex gap-2">
                <input
                  className={input}
                  list="skill-suggestions"
                  value={skillName}
                  onChange={(e) => setSkillName(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      addSkill(skillName);
                    }
                  }}
                  placeholder="e.g. Python, Mathematics, SQL"
                  data-testid="ob-skill"
                />
                <Button variant="secondary" className="rounded-full" onPress={() => addSkill(skillName)} isDisabled={!skillName.trim()}>
                  Add
                </Button>
                <datalist id="skill-suggestions">
                  {[...o.skills, ...o.technologies.slice(0, 150)].map((s) => (
                    <option key={s} value={s} />
                  ))}
                </datalist>
              </div>
              <ul className="flex flex-col gap-2" aria-label="Your skills">
                {skills.map((s: SkillLevel, i) => (
                  <li key={s.name} className="flex flex-wrap items-center gap-3 rounded-2xl bg-surface-2 px-4 py-2 ring-1 ring-line">
                    <span className="min-w-32 flex-1 text-sm font-semibold">{s.name}</span>
                    <select
                      aria-label={`Level of ${s.name}`}
                      value={s.level ?? 3}
                      onChange={(e) => set("skills_have", skills.map((x, j) => (j === i ? { ...x, level: Number(e.target.value) } : x)))}
                      className="h-9 rounded-full bg-surface-3 px-3 text-xs outline-none"
                    >
                      {LEVELS.map((l, j) => (
                        <option key={l} value={j + 1}>
                          {j + 1} · {l}
                        </option>
                      ))}
                    </select>
                    <button type="button" onClick={() => set("skills_have", skills.filter((_, j) => j !== i))} aria-label={`Remove ${s.name}`} className="text-text-3 hover:text-text">
                      <X className="size-4" />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
            <TagInput
              label="Skills and technologies you want to learn"
              value={p.skills_want ?? []}
              onChange={(v) => set("skills_want", v)}
              suggestions={[...o.technologies.slice(0, 120), ...o.skills]}
              testId="ob-skills-want"
            />
          </>
        )}

        {step === 3 && (
          <>
            <p className="text-sm text-text-2">
              Choose target occupations from O*NET (1,000+ occupations with skill and technology requirements). Your skill gap and roadmap
              are computed against the first one.
            </p>
            <TagInput
              label="Target careers"
              value={p.career_goals ?? []}
              onChange={(v) => set("career_goals", v.filter((x) => careerIds.includes(x)))}
              suggestions={careerIds}
              renderLabel={(v) => careerTitle(v, o.careers)}
              placeholder="Search occupations, e.g. data scientist"
              max={5}
              testId="ob-careers"
            />
          </>
        )}

        {step === 4 && (
          <>
            <div className="flex flex-col gap-2">
              <span className={labelCls}>Preferred formats</span>
              <div className="flex flex-wrap gap-2">
                {Object.entries(FORMAT_LABEL).map(([k, label]) => {
                  const on = (p.preferred_formats ?? []).includes(k);
                  return (
                    <button
                      key={k}
                      type="button"
                      aria-pressed={on}
                      onClick={() => set("preferred_formats", on ? (p.preferred_formats ?? []).filter((x) => x !== k) : [...(p.preferred_formats ?? []), k])}
                      className={`rounded-full px-4 py-2 text-sm font-semibold ${on ? "bg-white text-black" : "bg-surface-2 text-text-2 ring-1 ring-line"}`}
                    >
                      {on && <Check className="mr-1 inline size-4" aria-hidden />}
                      {label}
                    </button>
                  );
                })}
              </div>
            </div>
            <div className="flex flex-col gap-2">
              <span className={labelCls}>Languages you can study in</span>
              <div className="flex flex-wrap gap-2">
                {Object.keys(o.languages).map((code) => {
                  const on = (p.languages ?? []).includes(code);
                  return (
                    <button
                      key={code}
                      type="button"
                      aria-pressed={on}
                      onClick={() => set("languages", on ? (p.languages ?? []).filter((x) => x !== code) : [...(p.languages ?? []), code])}
                      className={`rounded-full px-4 py-2 text-sm font-semibold ${on ? "bg-white text-black" : "bg-surface-2 text-text-2 ring-1 ring-line"}`}
                    >
                      {langName(code)}
                    </button>
                  );
                })}
              </div>
              <span className="text-xs text-text-3">Recommendations in other languages are ranked lower, not hidden; the roadmap uses only these languages. MOOCCubeX courses are in Chinese.</span>
            </div>
            <div className="grid gap-5 sm:grid-cols-2">
              <Field label={`Weekly study hours: ${p.weekly_hours ?? 10}`} hint="Used by the roadmap (assumption: ~6 h/week per course).">
                <input type="range" min={2} max={40} step={1} value={p.weekly_hours ?? 10} onChange={(e) => set("weekly_hours", Number(e.target.value))} className="accent-[var(--accent-fill)]" />
              </Field>
              <Field label="Preferred level">
                <select className={input} value={p.preferred_level ?? ""} onChange={(e) => set("preferred_level", e.target.value || null)}>
                  <option value="">No preference</option>
                  {o.levels.map((l) => (
                    <option key={l} value={l}>
                      {l}
                    </option>
                  ))}
                </select>
              </Field>
            </div>
          </>
        )}
      </section>

      {save.error && <ErrorAlert error={save.error} />}

      <div className="flex items-center justify-between gap-3">
        <Button variant="secondary" className="rounded-full" isDisabled={step === 0} onPress={() => setStep((s) => s - 1)}>
          <ChevronLeft className="size-4" aria-hidden /> Back
        </Button>
        <div className="flex gap-2">
          {!last && (
            <Button variant="ghost" className="rounded-full" onPress={() => save.mutate(false)} isDisabled={save.isPending}>
              Save draft
            </Button>
          )}
          {last ? (
            <Button variant="primary" className="rounded-full" onPress={() => save.mutate(true)} isDisabled={save.isPending} data-testid="ob-finish">
              <Check className="size-4" aria-hidden /> Finish and see recommendations
            </Button>
          ) : (
            <Button
              variant="primary"
              className="rounded-full"
              onPress={() => {
                save.mutate(false);
                setStep((s) => s + 1);
              }}
              data-testid="ob-next"
            >
              Next <ChevronRight className="size-4" aria-hidden />
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
