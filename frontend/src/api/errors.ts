import axios from 'axios'

/** Backend messages stay in English (stable API contract); the UI shows Vietnamese. */
const MESSAGES: Record<string, string> = {
  'Incorrect username/email or password': 'Sai tên đăng nhập/email hoặc mật khẩu.',
  'Account is disabled': 'Tài khoản đã bị khóa. Vui lòng liên hệ quản trị viên.',
  'Email is already registered': 'Email này đã được đăng ký.',
  'Username is already taken': 'Tên đăng nhập đã có người dùng.',
  'Email or username already exists': 'Email hoặc tên đăng nhập đã tồn tại.',
  'Too many attempts, please try again later': 'Bạn thử quá nhiều lần. Vui lòng đợi một lúc rồi thử lại.',
  'Current password is incorrect': 'Mật khẩu hiện tại không đúng.',
  'New password must be different from the current password': 'Mật khẩu mới phải khác mật khẩu hiện tại.',
  'This reset link is invalid or has already been used': 'Liên kết không hợp lệ hoặc đã được sử dụng.',
  'This reset link has expired': 'Liên kết đã hết hạn. Hãy yêu cầu liên kết mới.',
  'Session expired, please sign in again': 'Phiên đăng nhập đã hết hạn, vui lòng đăng nhập lại.',
  'Insufficient permissions': 'Bạn không có quyền thực hiện thao tác này.',
  'You cannot demote or deactivate your own admin account': 'Bạn không thể tự hạ quyền hoặc khóa tài khoản của chính mình.',
  'At least one active admin must remain': 'Hệ thống phải còn ít nhất một quản trị viên đang hoạt động.',
  'User not found': 'Không tìm thấy người dùng.',
  'Password must be at most 72 bytes': 'Mật khẩu tối đa 72 byte.',
  'Password must contain at least one letter and one digit': 'Mật khẩu cần ít nhất 1 chữ cái và 1 chữ số.',
}

const FIELD: Record<string, string> = {
  email: 'Email',
  username: 'Tên đăng nhập',
  password: 'Mật khẩu',
  new_password: 'Mật khẩu mới',
  current_password: 'Mật khẩu hiện tại',
  full_name: 'Họ và tên',
  token: 'Liên kết',
}

function translate(msg: string): string {
  const clean = msg.replace(/^Value error, /, '')
  if (MESSAGES[clean]) return MESSAGES[clean]
  if (/valid email/i.test(clean)) return 'Email không hợp lệ.'
  if (/at least 8 characters/i.test(clean)) return 'Tối thiểu 8 ký tự.'
  return clean
}

export function getErrorMessage(err: unknown, fallback = 'Đã có lỗi xảy ra. Vui lòng thử lại.'): string {
  if (!axios.isAxiosError(err)) return fallback
  if (!err.response) return 'Không thể kết nối tới máy chủ. Kiểm tra mạng rồi thử lại.'
  if (err.response.status >= 500) return 'Máy chủ đang gặp sự cố. Vui lòng thử lại sau.'
  const detail = (err.response.data as { detail?: unknown } | undefined)?.detail
  if (typeof detail === 'string') return translate(detail)
  if (Array.isArray(detail) && detail.length > 0) {
    // FastAPI / Pydantic 422 validation errors
    const first = detail[0] as { msg?: string; loc?: unknown[] }
    const key = Array.isArray(first.loc) ? String(first.loc[first.loc.length - 1]) : ''
    const msg = translate(first.msg ?? '')
    return key && FIELD[key] ? `${FIELD[key]}: ${msg}` : msg || fallback
  }
  return fallback
}
