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

// Định dạng số giây dạng đồng hồ.
export const fmtClock = (seconds: number): string => {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  return [h, m, s].map((n) => String(n).padStart(2, '0')).join(':')
}

// Định dạng số phút.
export const fmtMinutes = (min: number): string => (min >= 60 ? `${Math.floor(min / 60)}h ${String(min % 60).padStart(2, '0')}m` : `${min}m`)

// Định dạng ngày giờ.
export const fmtDateTime = (iso: string): string =>
  new Date(iso).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' })

// Định dạng ngày.
export const fmtDate = (iso: string): string =>
  new Date(iso).toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric' })

// Định dạng ngày ngắn.
export const fmtDayShort = (ymd: string): string => {
  const d = new Date(`${ymd}T00:00:00`)
  return d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' })
}

// Tên thứ trong tuần.
export const fmtWeekday = (ymd: string): string => {
  const d = new Date(`${ymd}T00:00:00`)
  return ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'][d.getDay()] ?? ''
}

// Thời gian đã trôi qua kể từ một mốc.
export const timeAgo = (iso: string): string => {
  const diff = Math.round((Date.now() - new Date(iso).getTime()) / 1000)
  if (diff < 60) return 'vừa xong'
  if (diff < 3600) return `${Math.floor(diff / 60)} phút trước`
  if (diff < 86400) return `${Math.floor(diff / 3600)} giờ trước`
  return `${Math.floor(diff / 86400)} ngày trước`
}
