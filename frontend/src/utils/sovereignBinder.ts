export interface SovereignBinderOptions {
  binderType: 'transaction' | 'instrument' | 'report' | 'record';
  title: string;
  primaryId?: string | null;
  subtitle?: string;
  badges?: string[];
  data: unknown;
}

const escapeHtml = (value: string) =>
  value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');

const sanitizeFilePart = (value: string) =>
  value
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '') || 'binder';

const prettyJson = (data: unknown) => JSON.stringify(data, null, 2) ?? '{}';

const buildBinderHtml = ({ binderType, title, primaryId, subtitle, badges, data }: SovereignBinderOptions) => {
  const issuedAt = new Date().toISOString();
  const badgeMarkup = (badges ?? [])
    .map((badge) => `<span class="badge">${escapeHtml(badge)}</span>`)
    .join('');

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>${escapeHtml(title)} - Sovereign Binder</title>
  <style>
    :root {
      color-scheme: light;
      --ink: #162033;
      --muted: #5f6b82;
      --line: #d6dce8;
      --panel: #ffffff;
      --accent: #0c6b58;
      --accent-soft: #e6f4ef;
      --bg: #f5f7fb;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 32px;
      background: linear-gradient(180deg, #f8fafc 0%, #eef3f9 100%);
      color: var(--ink);
      font-family: "Segoe UI", Arial, sans-serif;
    }
    .binder {
      max-width: 1040px;
      margin: 0 auto;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 20px;
      overflow: hidden;
      box-shadow: 0 22px 60px rgba(22, 32, 51, 0.12);
    }
    .hero {
      padding: 32px;
      background: linear-gradient(135deg, #0c6b58 0%, #153b69 100%);
      color: #ffffff;
    }
    .hero h1 { margin: 0 0 8px; font-size: 30px; }
    .hero p { margin: 0; opacity: 0.9; }
    .meta {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 16px;
      padding: 24px 32px;
      border-bottom: 1px solid var(--line);
      background: #fbfcfe;
    }
    .meta-card {
      padding: 14px 16px;
      border: 1px solid var(--line);
      border-radius: 14px;
      background: #ffffff;
    }
    .meta-card .label {
      display: block;
      font-size: 11px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
      margin-bottom: 6px;
    }
    .meta-card .value {
      font-size: 15px;
      font-weight: 600;
      word-break: break-word;
    }
    .badges {
      padding: 0 32px 24px;
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }
    .badge {
      display: inline-flex;
      align-items: center;
      padding: 7px 12px;
      border-radius: 999px;
      background: var(--accent-soft);
      color: var(--accent);
      border: 1px solid rgba(12, 107, 88, 0.18);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.04em;
      text-transform: uppercase;
    }
    .section {
      padding: 0 32px 32px;
    }
    .section h2 {
      margin: 0 0 14px;
      font-size: 18px;
    }
    pre {
      margin: 0;
      padding: 20px;
      overflow: auto;
      border-radius: 16px;
      border: 1px solid var(--line);
      background: #0f1724;
      color: #d9e4f2;
      font-size: 13px;
      line-height: 1.6;
      white-space: pre-wrap;
      word-break: break-word;
    }
  </style>
</head>
<body>
  <article class="binder">
    <header class="hero">
      <h1>${escapeHtml(title)}</h1>
      <p>${escapeHtml(subtitle ?? 'Sovereign binder generated from the live operator surface.')}</p>
    </header>
    <section class="meta">
      <div class="meta-card"><span class="label">Binder Type</span><span class="value">${escapeHtml(binderType)}</span></div>
      <div class="meta-card"><span class="label">Primary ID</span><span class="value">${escapeHtml(primaryId || 'Not supplied')}</span></div>
      <div class="meta-card"><span class="label">Issued At</span><span class="value">${escapeHtml(issuedAt)}</span></div>
      <div class="meta-card"><span class="label">Integrity</span><span class="value">LIVE SURFACE SNAPSHOT</span></div>
    </section>
    ${badgeMarkup ? `<section class="badges">${badgeMarkup}</section>` : ''}
    <section class="section">
      <h2>Snapshot Payload</h2>
      <pre>${escapeHtml(prettyJson(data))}</pre>
    </section>
  </article>
</body>
</html>`;
};

export const generateSovereignBinder = (options: SovereignBinderOptions) => {
  const html = buildBinderHtml(options);
  const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  const fileStem = sanitizeFilePart(`${options.binderType}-${options.primaryId || options.title}`);

  anchor.href = url;
  anchor.download = `${fileStem}-sovereign-binder.html`;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);

  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
};