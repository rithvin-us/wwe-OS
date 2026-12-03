# Login token keys (RS256)

The backend signs login tokens. The web app checks them at the edge
(`apps/web/src/proxy.ts`) before showing any page. With an RSA key pair, the
web app holds only the public key: it can verify tokens but never create one.

## Set up

1. Generate a key pair on a trusted machine:
   ```
   openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out jwt.pem
   openssl pkey -in jwt.pem -pubout -out jwt.pub
   ```
2. Backend (Render `JWT_PRIVATE_KEY`, or `.env.prod` on the self-hosted
   server): the contents of `jwt.pem`. In an env file, write it on one line
   with `\n` for each newline:
   `awk 'NF {printf "%s\\n", $0}' jwt.pem`.
3. Web (Vercel `JWT_PUBLIC_KEY`): the contents of `jwt.pub`, the same way.
4. Deploy the backend first, then the web app.
5. Delete `jwt.pem` from the machine you generated it on, once it is stored
   in the backend's settings.

Everyone signs in again once: tokens signed with the old HS256 secret stop
verifying.

## Behaviour

| Backend `JWT_PRIVATE_KEY` | Web `JWT_PUBLIC_KEY` | Result |
| --- | --- | --- |
| unset | unset | HS256; the edge only checks the cookies exist (local dev) |
| set | set | RS256; the edge verifies signature, expiry and token type |
| set | unset | RS256; the edge only checks the cookies exist |
| unset | set | Every page sends you to /login: never deploy this way |

An expired access token with a valid refresh token still loads the page;
`SessionRefresh` renews it. Forged or expired cookies are deleted on the way
to /login. Django still authorizes every API call either way.

Never give the web app `DJANGO_SECRET_KEY` or `JWT_PRIVATE_KEY`.

## Rotating

Generate a new pair and set both values. Everyone signs in again.
