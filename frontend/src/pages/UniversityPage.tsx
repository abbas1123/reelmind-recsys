import { Button } from "@heroui/react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Download, Upload } from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import { CenterSpinner, ErrorAlert, Notice } from "../components/Feedback";

export default function UniversityPage() {
  const qc = useQueryClient();
  const status = useQuery({ queryKey: ["university"], queryFn: api.universityStatus });
  const [file, setFile] = useState<File | null>(null);
  const upload = useMutation({
    mutationFn: (f: File) => api.importUniversity(f),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["university"] });
      qc.invalidateQueries({ queryKey: ["recs"] });
      qc.invalidateQueries({ queryKey: ["options"] });
      qc.invalidateQueries({ queryKey: ["health"] });
    },
  });

  if (status.isLoading) return <CenterSpinner />;
  if (status.error) return <ErrorAlert error={status.error} onRetry={() => status.refetch()} />;
  const s = status.data!;
  const report = (upload.data ?? s.report) as { row_errors?: Array<{ row: number; errors: string[] }>; missing_columns?: string[]; duplicates_dropped?: number; accepted_rows?: number; input_rows?: number } | undefined;

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6">
      <header className="flex flex-col gap-2">
        <p className="text-sm font-semibold text-brand">University elective catalogue</p>
        <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Official electives</h1>
        <p className="text-text-2">
          Electives of a specific university are only recommended after the institution imports its official catalogue. The system
          never generates or guesses courses. The template contains column headers only.
        </p>
      </header>

      <section className="flex flex-col gap-3 rounded-3xl bg-surface-1 p-6 ring-1 ring-line" data-testid="university-status">
        <p className="flex items-center gap-2 text-lg font-bold">
          <Building2 className="size-5 text-gold" aria-hidden />
          {s.status === "imported" ? `Imported: ${s.accepted_rows} electives` : "Awaiting official data"}
        </p>
        {s.status === "imported" ? (
          <p className="text-sm text-text-2">
            File {s.file}, imported {s.imported_at}. Electives now appear in dashboards and roadmaps.
          </p>
        ) : (
          <p className="text-sm text-text-2">No catalogue imported. The “University electives” section of every dashboard says so instead of showing courses.</p>
        )}
      </section>

      <section className="flex flex-col gap-4 rounded-3xl bg-surface-1 p-6 ring-1 ring-line">
        <h2 className="text-lg font-bold">Import a catalogue (CSV or Excel)</h2>
        <p className="text-sm text-text-2">
          Required columns: <code className="rounded bg-surface-2 px-1.5 py-0.5 text-[13px]">{s.required.join(", ")}</code>. List fields
          (prerequisites, learning outcomes, skill tags, subject categories) use “;” separators. Importing rebuilds the catalogue index (about a
          minute with embeddings).
        </p>
        <details className="text-sm text-text-3">
          <summary className="cursor-pointer font-semibold text-text-2">All {s.columns.length} columns</summary>
          <p className="mt-2 font-mono text-xs leading-relaxed">{s.columns.join(", ")}</p>
        </details>
        <div className="flex flex-wrap items-center gap-3">
          <a href="/api/university/template" className="inline-flex h-10 items-center gap-2 rounded-full bg-surface-2 px-4 text-sm font-semibold ring-1 ring-line hover:bg-surface-3">
            <Download className="size-4" aria-hidden /> Download template
          </a>
          <input
            type="file"
            accept=".csv,.xlsx,.xls"
            aria-label="Catalogue file"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="text-sm file:mr-3 file:rounded-full file:border-0 file:bg-surface-3 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-text"
          />
          <Button variant="primary" className="rounded-full" isDisabled={!file || upload.isPending} onPress={() => file && upload.mutate(file)}>
            <Upload className="size-4" aria-hidden /> {upload.isPending ? "Importing…" : "Validate and import"}
          </Button>
        </div>
        {upload.error && <ErrorAlert error={upload.error} />}
        {upload.data && <Notice title="Imported">{String(upload.data.accepted_rows)} rows accepted. Recommendations were refreshed.</Notice>}
      </section>

      {report && (
        <section className="flex flex-col gap-3 rounded-3xl bg-surface-1 p-6 ring-1 ring-line">
          <h2 className="text-lg font-bold">Validation report</h2>
          <p className="text-sm text-text-2">
            {report.input_rows} rows read · {report.accepted_rows} accepted · {report.duplicates_dropped} duplicates dropped
            {report.missing_columns && report.missing_columns.length > 0 && <> · missing optional columns: {report.missing_columns.join(", ")}</>}
          </p>
          {report.row_errors && report.row_errors.length > 0 && (
            <ul className="max-h-72 overflow-auto text-sm text-text-2">
              {report.row_errors.slice(0, 200).map((e) => (
                <li key={e.row}>
                  Row {e.row}: {e.errors.join("; ")}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
