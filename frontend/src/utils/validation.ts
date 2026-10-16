/** Client-side mirrors of the backend Pydantic rules (server stays the source of truth). */
export const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
export const USERNAME_RE = /^[a-zA-Z0-9_.-]{3,100}$/

export function passwordError(pw: string): string | null {
  if (pw.length < 8) return 'Tối thiểu 8 ký tự'
  if (new TextEncoder().encode(pw).length > 72) return 'Tối đa 72 byte'
  if (!/[A-Za-z]/.test(pw) || !/\d/.test(pw)) return 'Cần ít nhất 1 chữ cái và 1 chữ số'
  return null
}
