import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import type { Api } from "@/lib/api"
import { useSession } from "@/lib/store"
import type { Job, LibraryRecord } from "@/lib/types"

export const ApiContext = React.createContext<Api | null>(null)

export function useApi(): Api {
  const api = React.useContext(ApiContext)
  if (!api) throw new Error("ApiContext belum siap")
  return api
}

export function useMeta() {
  const api = useApi()
  return useQuery({ queryKey: ["meta"], queryFn: () => api.meta(), staleTime: Infinity })
}

export function useLibrary() {
  const api = useApi()
  const query = useQuery({ queryKey: ["library"], queryFn: () => api.library() })
  const byKey = React.useMemo(() => {
    const map = new Map<string, LibraryRecord>()
    for (const record of query.data ?? []) map.set(record.key, record)
    return map
  }, [query.data])
  return { ...query, byKey }
}

export function useArchive(enabled = true) {
  const api = useApi()
  return useQuery({ queryKey: ["archive"], queryFn: () => api.archive(), enabled })
}

export function useScores(jobs: Job[]) {
  const api = useApi()
  const cv = useSession((s) => s.cv)
  const signature = React.useMemo(() => jobs.map((j) => `${j._key}:${j._state ?? ""}`).join("|"), [jobs])
  return useQuery({
    queryKey: ["scores", cv.length, cv.slice(0, 64), signature],
    queryFn: () => api.score(cv, jobs),
    enabled: Boolean(cv) && jobs.length > 0,
    placeholderData: (previous) => previous,
  })
}

export function useFavorite() {
  const api = useApi()
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ jobs, favorite }: { jobs: Job[]; favorite: boolean }) => api.setFavorite(jobs, favorite),
    onSuccess: () => client.invalidateQueries({ queryKey: ["library"] }),
  })
}

export function useTrack() {
  const api = useApi()
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ job, stage, note }: { job: Job; stage: string; note: string }) => api.track(job, stage, note),
    onSuccess: () => client.invalidateQueries({ queryKey: ["library"] }),
  })
}
