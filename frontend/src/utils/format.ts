// Hàm định dạng thời gian và ngày tháng tiếng Việt.

// Định dạng số giây thành giờ phút.
export const fmtDuration = (seconds: number): string => {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  if (h > 0) return `${h} giờ ${m} phút`
  if (m > 0) return `${m} phút ${String(s).padStart(2, '0')} giây`
  return `${s} giây`
}

// Định dạng số phút.
export const fmtMinutes = (min: number): string => (min >= 60 ? `${Math.floor(min / 60)}h ${String(min % 60).padStart(2, '0')}m` : `${min}m`)

// Định dạng ngày giờ.
export const fmtDateTime = (iso: string): string =>
  new Date(iso).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' })

// Định dạng ngày.
export const fmtDate = (iso: string): string =>
  new Date(iso).toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric' })

// Định dạng ngày ngắn dd/MM giống nhau trên mọi trình duyệt.
export const fmtDayShort = (ymd: string): string => `${ymd.slice(8, 10)}/${ymd.slice(5, 7)}`

// Định dạng khoảng ngày dễ đọc, ví dụ 6 đến 12 tháng 12, 2026.
export const fmtDateRange = (from: string, to: string): string => {
  const [y1, m1, d1] = from.split('-').map(Number)
  const [y2, m2, d2] = to.split('-').map(Number)
  if (y1 !== y2) return `${d1} tháng ${m1}, ${y1} – ${d2} tháng ${m2}, ${y2}`
  if (m1 !== m2) return `${d1} tháng ${m1} – ${d2} tháng ${m2}, ${y2}`
  return `${d1} – ${d2} tháng ${m2}, ${y2}`
}

// Thời gian đã trôi qua kể từ một mốc.
export const timeAgo = (iso: string): string => {
  const diff = Math.round((Date.now() - new Date(iso).getTime()) / 1000)
  if (diff < 60) return 'vừa xong'
  if (diff < 3600) return `${Math.floor(diff / 60)} phút trước`
  if (diff < 86400) return `${Math.floor(diff / 3600)} giờ trước`
  return `${Math.floor(diff / 86400)} ngày trước`
}

// Ngày theo giờ máy dạng YYYY-MM-DD.
export const toYmd = (d: Date): string =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

// Cộng trừ số ngày vào chuỗi YYYY-MM-DD.
export const addDays = (ymd: string, n: number): string => {
  const d = new Date(`${ymd}T00:00:00`)
  d.setDate(d.getDate() + n)
  return toYmd(d)
}

// Định dạng ngày đầy đủ kèm thứ.
export const fmtDayLong = (ymd: string): string => {
  const d = new Date(`${ymd}T00:00:00`)
  const wd = ['Chủ nhật', 'Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy'][d.getDay()]
  return `${wd}, ${d.getDate()} tháng ${d.getMonth() + 1}, ${d.getFullYear()}`
}
