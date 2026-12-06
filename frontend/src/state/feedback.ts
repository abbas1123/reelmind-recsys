import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { FeedbackStatus } from "../api/types";
import { useProfile } from "./profile";

/** Accept / reject / save / complete / rate a resource; every recommendation list refreshes afterwards. */
export function useFeedback() {
  const { profileId } = useProfile();
  const qc = useQueryClient();
  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ["recs"] });
    qc.invalidateQueries({ queryKey: ["feedback"] });
    qc.invalidateQueries({ queryKey: ["resource"] });
    qc.invalidateQueries({ queryKey: ["user", profileId] });
  };
  const set = useMutation({
    mutationFn: (v: { id: string; status?: FeedbackStatus | null; rating?: number | null }) =>
      api.setFeedback(profileId!, v.id, { status: v.status ?? null, rating: v.rating ?? null }),
    onSuccess: invalidate,
  });
  const clear = useMutation({ mutationFn: (id: string) => api.clearFeedback(profileId!, id), onSuccess: invalidate });
  return { enabled: profileId !== null, set, clear };
}
