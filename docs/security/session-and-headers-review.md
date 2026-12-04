# Security Headers, Cookie Hygiene & JWT Session Review

Reviewed files:
- `platform/config/settings.py`
- `apps/web/next.config.ts`
- `apps/web/src/app/api/auth/{login,refresh,logout,face/login}/route.ts`

## Verified Controls
| Control | Configuration | Status |
|---|---|---|
| Cookie storage of tokens | BFF routes store `access` and `refresh` JWTs in `HttpOnly`, `SameSite=Lax`, `Path=/` cookies; JS never touches raw tokens. | Verified |
| `Secure` cookie flag | `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True` when `IS_PRODUCTION`; Next.js auth routes set `secure: process.env.NODE_ENV === "production"`. | Verified |
| Refresh token rotation | `SIMPLE_JWT["ROTATE_REFRESH_TOKENS"] = True` and `BLACKLIST_AFTER_ROTATION = True`; `/api/auth/logout/` revokes upstream refresh token. | Verified |
| Token lifetimes | `ACCESS_TOKEN_LIFETIME = 15m`, `REFRESH_TOKEN_LIFETIME = 7d` (30d with `remember_me`). | Verified |
| Throttling | Scoped DRF rates: `login` (`10/minute`), `face_login` (`10/minute`), `password_reset` (`5/hour`), `ingestion` (`60/minute`), `user` (`1000/hour`), `anon` (`100/hour`). | Verified |
| Transport & Framing | HSTS (`max-age=31536000; includeSubDomains` + `preload` on Django prod), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`. | Verified |
| Content Security Policy | `Content-Security-Policy-Report-Only` active on `apps/web/next.config.ts` (`frame-ancestors 'none'`, `object-src 'none'`). Note: promote from Report-Only to enforcing `Content-Security-Policy` once nonce/strict-dynamic script strategy is adopted for Next.js inline runtime scripts. | Documented follow-up |
