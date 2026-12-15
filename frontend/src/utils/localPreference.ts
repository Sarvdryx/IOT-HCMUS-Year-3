export function readLocalPreference(key: string): unknown {
  try {
    return JSON.parse(window.localStorage.getItem(key) ?? 'null')
  } catch {
    return null
  }
}

export function writeLocalPreference(key: string, value: unknown): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(value))
  } catch {
    // Vẫn cho phép thao tác khi trình duyệt chặn bộ nhớ cục bộ.
  }
}
