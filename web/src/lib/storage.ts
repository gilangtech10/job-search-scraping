/** Penyimpanan peramban yang tidak pernah melempar galat (mis. di frame bersandbox atau mode privat). */

function safe(kind: "localStorage" | "sessionStorage") {
  const memory = new Map<string, string>()
  const backend = (): Storage | null => {
    try {
      return window[kind]
    } catch {
      return null
    }
  }
  return {
    get(key: string): string | null {
      try {
        return backend()?.getItem(key) ?? memory.get(key) ?? null
      } catch {
        return memory.get(key) ?? null
      }
    },
    set(key: string, value: string) {
      memory.set(key, value)
      try {
        backend()?.setItem(key, value)
      } catch {
        /* simpan di memori saja */
      }
    },
    remove(key: string) {
      memory.delete(key)
      try {
        backend()?.removeItem(key)
      } catch {
        /* abaikan */
      }
    },
  }
}

export const local = safe("localStorage")
export const session = safe("sessionStorage")
