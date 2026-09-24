# KoreNet Chat - native Android

Native Kotlin/Compose client for the KoreNet chat-gateway. This is a rebuild of
the Capacitor app in `../mobile`, not a wrapper: it talks to the gateway HTTP API
directly and renders its own UI.

## Identity and upgrade path

Same `applicationId` as the Capacitor build (`cloud.korenet.chat`), so it installs
as an **upgrade** rather than a second app. Two consequences, both hard requirements:

- It must be signed with the **same keystore** (`korenet-chat-release.keystore`).
  A different key makes Android reject the update with a signature mismatch.
- Its `versionCode` must exceed the shipped Capacitor build. Capacitor is `50000`
  (5.0.0); this is `50100`.

Until cutover both projects exist. Only one should be published at a time.

## API contract

Implemented against `services/chat-gateway/app/main.py`:

- `GET /api/agents` -> `{ agents: [...], count }`
- `POST /api/chat` -> `text/event-stream`, frames `start`, `delta`, `error`, `done`

Every request carries `x-correlation-id`. Stream failures surface as
`ChatEvent.Failure` and are shown in the UI - a dropped stream is never presented
as a completed answer.

## Build

```bash
# Unit tests (no device needed)
./gradlew :app:testDebugUnitTest

# Release APK - requires signing/keystore.properties, else falls back to debug signing
./gradlew :app:assembleRelease
```

`signing/keystore.properties` mirrors the Capacitor project:

```
storeFile=../signing/korenet-chat-release.keystore
storePassword=...
keyAlias=korenet-chat
keyPassword=...
```

That file and the keystore are gitignored. The keystore is backed up as
`koreconfigsa/benjii` blobs; the `az` user lacks Blob Data RBAC, so use
`--account-key` for blob operations.

## Not yet implemented

- Entra/MSAL sign-in. The gateway exposes `/api/auth/config`; the Capacitor build
  inherits the web MSAL session, which a native client cannot do. `ChatApi` takes
  a `tokenProvider` so a bearer token can be supplied once auth lands.
- Session history browsing (`GET /api/sessions` is wired in the API but not the UI).
- Voice (`/api/tts`, `/api/stt`) and image (`/api/image`) surfaces.
