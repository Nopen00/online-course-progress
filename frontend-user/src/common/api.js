// 모든 API는 POST + 쿠키(credentials: include). 토큰은 HttpOnly 쿠키라 JS에서 다루지 않는다.
const SIDE = import.meta.env.VITE_SIDE || 'user'
const BASE = `${import.meta.env.VITE_API_BASE || 'http://localhost:8000'}/api/${SIDE}`

export class ApiError extends Error {
  constructor(status, body) {
    super(body?.message || '데이터를 불러오지 못했습니다.')
    this.status = status
    this.field = body?.field
    this.code = body?.code
  }
}

export async function api(path, body, { raw = false } = {}) {
  const isForm = body instanceof FormData
  let res
  try {
    res = await fetch(BASE + path, {
      method: 'POST',
      credentials: 'include',
      headers: isForm ? {} : { 'Content-Type': 'application/json' },
      body: isForm ? body : JSON.stringify(body ?? {}),
    })
  } catch {
    throw new ApiError(0, { message: '서버에 연결하지 못했습니다.' })
  }
  if (raw && res.ok) return res
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    if (res.status === 401 && path !== '/auth/login' && path !== '/auth/me') window.dispatchEvent(new Event('auth:expired'))
    throw new ApiError(res.status, data)
  }
  return data
}
