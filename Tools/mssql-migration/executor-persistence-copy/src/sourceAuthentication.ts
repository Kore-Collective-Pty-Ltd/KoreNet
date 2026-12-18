import { readFile, stat } from 'node:fs/promises';

export const SOURCE_PASSWORD_PATH = '/mnt/executor-copy-source/password';

async function readMountedPassword(): Promise<string> {
  const metadata = await stat(SOURCE_PASSWORD_PATH);
  if (!metadata.isFile() || metadata.size < 1 || metadata.size > 4096) throw new Error('SOURCE_CREDENTIAL_FILE_INVALID');
  return readFile(SOURCE_PASSWORD_PATH, 'utf8');
}

export function sourceAuthentication(env: NodeJS.ProcessEnv, entraPassword: () => Promise<string>,
  mountedPassword: () => Promise<string> = readMountedPassword) {
  const mode = env.EXECUTOR_COPY_SOURCE_AUTH ?? 'entra';
  if (mode !== 'entra' && mode !== 'mounted-password') throw new Error('SOURCE_AUTH_MODE_INVALID');
  const user = env.EXECUTOR_COPY_SOURCE_USER ?? env.EXECUTOR_COPY_SOURCE_ENTRA_USER;
  if (typeof user !== 'string' || !user.trim() || user.length > 256) throw new Error('SOURCE_USER_REQUIRED');
  return { user, password: async (): Promise<string> => {
    const password = await (mode === 'entra' ? entraPassword() : mountedPassword());
    if (typeof password !== 'string' || !password.length || Buffer.byteLength(password) > 4096)
      throw new Error('SOURCE_CREDENTIAL_INVALID');
    return password;
  } };
}