const fs = require('node:fs');
const https = require('node:https');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { readClientTls } = require('../dist/clientTls.js');

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ull-tls-'));
const file = name => path.join(dir, name);
const read = name => fs.readFileSync(file(name));
const openssl = (...args) => execFileSync('openssl', args, { cwd: dir, stdio: 'pipe' });
const env = {
  KORENET_CLIENT_CERT_FILE: file('tls.crt'),
  KORENET_CLIENT_KEY_FILE: file('tls.key'),
  KORENET_CA_FILE: file('ca.crt'),
};
let server;

function rotate(name) {
  fs.copyFileSync(file(name + '.crt'), file('tls.crt'));
  fs.copyFileSync(file(name + '.key'), file('tls.key'));
}

beforeAll(async () => {
  const request = ['req', '-new', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1', '-nodes'];
  openssl(...request, '-x509', '-days', '1', '-subj', '/CN=test-ca', '-addext',
    'basicConstraints=critical,CA:TRUE', '-keyout', 'ca.key', '-out', 'ca.crt');
  for (const name of ['server', 'one', 'two']) {
    fs.writeFileSync(file('extensions'), 'basicConstraints=CA:FALSE\nextendedKeyUsage=' +
      (name === 'server' ? 'serverAuth\nsubjectAltName=IP:127.0.0.1' : 'clientAuth'));
    openssl(...request, '-subj', '/CN=' + name, '-keyout', name + '.key', '-out', 'req.csr');
    openssl('x509', '-req', '-in', 'req.csr', '-CA', 'ca.crt', '-CAkey', 'ca.key',
      '-CAcreateserial', '-extfile', 'extensions', '-days', '1', '-out', name + '.crt');
  }
  server = https.createServer({
    cert: read('server.crt'), key: read('server.key'), ca: read('ca.crt'),
    requestCert: true, rejectUnauthorized: true,
  }, (req, res) => res.end(req.socket.getPeerCertificate().subject.CN));
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
});

afterAll(async () => {
  if (server) await new Promise(resolve => server.close(resolve));
  fs.rmSync(dir, { recursive: true, force: true });
});

function probe(config) {
  return new Promise((resolve, reject) => {
    https.get({ host: '127.0.0.1', port: server.address().port, ...readClientTls(config) }, res => {
      let body = '';
      res.on('data', chunk => { body += chunk; });
      res.on('end', () => resolve(body));
    }).on('error', reject);
  });
}

beforeEach(() => rotate('one'));

test('the next request presents the rotated certificate', async () => {
  await expect(probe(env)).resolves.toBe('one');
  rotate('two');
  await expect(probe(env)).resolves.toBe('two');
});

test('missing, mismatched or server-only credentials never fall back to anonymous TLS', () => {
  expect(() => readClientTls({})).toThrow();
  expect(() => readClientTls({ ...env, KORENET_CLIENT_KEY_FILE: file('missing') })).toThrow();
  fs.copyFileSync(file('two.key'), file('tls.key'));
  expect(() => readClientTls(env)).toThrow();
  rotate('server');
  expect(() => readClientTls(env)).toThrow();
});

test('expired credentials are rejected before sending a request', () => {
  const clock = jest.spyOn(Date, 'now').mockReturnValue(Date.now() + 172800000);
  try { expect(() => readClientTls(env)).toThrow(); } finally { clock.mockRestore(); }
});

test('a valid client certificate cannot bypass server trust', async () => {
  await expect(probe({ ...env, KORENET_CA_FILE: undefined })).rejects.toThrow();
});
