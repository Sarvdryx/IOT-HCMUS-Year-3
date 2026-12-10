// Khai báo kiểu cho biến môi trường Vite.
/// <reference types="vite/client" />

// Các biến VITE_ dùng trong app.
interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string
}

// Gắn env vào import.meta.
interface ImportMeta {
  readonly env: ImportMetaEnv
}
