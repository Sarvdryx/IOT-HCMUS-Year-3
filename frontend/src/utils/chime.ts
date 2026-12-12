// Phát tiếng bíp ngắn trên trình duyệt bằng Web Audio.
let audio: AudioContext | null = null

// Mở AudioContext trong lúc người dùng bấm nút để trình duyệt cho phép phát âm thanh về sau.
export function unlockAudio(): void {
  if (!audio) audio = new AudioContext()
  if (audio.state === 'suspended') void audio.resume()
}

// Phát vài tiếng bíp liên tiếp.
export function chime(times = 3): void {
  if (!audio) return
  for (let i = 0; i < times; i++) {
    const t = audio.currentTime + i * 0.35
    const osc = audio.createOscillator()
    const gain = audio.createGain()
    osc.frequency.value = 880
    gain.gain.setValueAtTime(0.0001, t)
    gain.gain.exponentialRampToValueAtTime(0.25, t + 0.02)
    gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.25)
    osc.connect(gain).connect(audio.destination)
    osc.start(t)
    osc.stop(t + 0.26)
  }
}

// Đóng AudioContext khi không còn dùng.
export function closeAudio(): void {
  void audio?.close()
  audio = null
}
