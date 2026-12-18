// Inject a release signingConfig into the Capacitor-generated
// android/app/build.gradle so `:app:assembleRelease` / `:app:bundleRelease`
// produce a signed APK/AAB.
//
// Reads credentials from mobile/signing/keystore.properties (gitignored),
// mirroring the verified korenation-mobile pattern. Properties required:
//   storeFile=..\signing\korenet-chat-release.keystore
//   storePassword=...
//   keyAlias=...
//   keyPassword=...
//
// If signing/keystore.properties is absent, this is a no-op and gradle falls
// back to the debug signing config (unsigned/debug build).
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..');
const propsPath = join(root, 'signing', 'keystore.properties');
const gradlePath = join(root, 'android', 'app', 'build.gradle');

if (!existsSync(propsPath)) {
  console.log('[signing] no signing/keystore.properties — leaving debug signing (unsigned build).');
  process.exit(0);
}
if (!existsSync(gradlePath)) {
  console.error(`[signing] ${gradlePath} not found. Run "npm run add:android" first.`);
  process.exit(1);
}

let gradle = readFileSync(gradlePath, 'utf8');
if (gradle.includes('// KORENET_RELEASE_SIGNING')) {
  console.log('[signing] release signingConfig already injected.');
  process.exit(0);
}

const loader = `
// KORENET_RELEASE_SIGNING
def k;`;

const signingBlock = `
    // KORENET_RELEASE_SIGNING
    signingConfigs {
        release {
            def props = new Properties()
            file("../../signing/keystore.properties").withInputStream { props.load(it) }
            storeFile file(props['storeFile'])
            storePassword props['storePassword']
            keyAlias props['keyAlias']
            keyPassword props['keyPassword']
        }
    }
`;

// Insert signingConfigs at the top of the android { ... } block and wire the
// release buildType to use it.
gradle = gradle.replace(/android\s*\{/, (m) => `${m}\n${signingBlock}`);
gradle = gradle.replace(
  /buildTypes\s*\{\s*release\s*\{/,
  (m) => `${m}\n            signingConfig signingConfigs.release`,
);

writeFileSync(gradlePath, gradle, 'utf8');
console.log('[signing] injected release signingConfig into android/app/build.gradle.');
