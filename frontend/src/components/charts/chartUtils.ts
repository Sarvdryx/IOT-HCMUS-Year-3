// Hàm dùng chung cho biểu đồ.

// Làm tròn giá trị lớn nhất của trục và chia vạch đều.
export function niceTicks(maxValue: number, count = 4): number[] {
  if (maxValue <= 0) return [0]
  const raw = maxValue / count
  const mag = 10 ** Math.floor(Math.log10(raw))
  const step = ([1, 2, 2.5, 5, 10].find((m) => m * mag >= raw) ?? 10) * mag
  const ticks: number[] = []
  for (let v = 0; v <= maxValue + step * 0.001; v += step) ticks.push(Math.round(v * 1000) / 1000)
  if ((ticks[ticks.length - 1] ?? 0) < maxValue) ticks.push((ticks[ticks.length - 1] ?? 0) + step)
  return ticks
}

// Rút gọn số lớn.
export function compact(n: number): string {
  if (Math.abs(n) >= 1_000_000) return `${Math.round(n / 100_000) / 10}M`
  if (Math.abs(n) >= 1_000) return `${Math.round(n / 100) / 10}K`
  return String(n)
}
