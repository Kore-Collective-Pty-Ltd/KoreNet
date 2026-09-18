import ast
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from flask import Flask, render_template, render_template_string


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = """
<script>
const currentPage = 'admin-forms';
const adminForms = {render: async () => {}};
const fixtureId = '11111111-1111-4111-8111-111111111111';
const lookupRequests = [];
async function api(path, options = {}) {
  lookupRequests.push({path, method:options.method || 'GET'});
  if (options.method && options.method !== 'GET') throw new Error('Writes forbidden in preview');
  if (path === '/admin-forms/operations') return {workflows:[{key:'transfer',label:'Synthetic transfer fixture',desk:'TEST',fields:[
    {key:'sourceAccountId',label:'Source account ID',kind:'uuid'},
    {key:'destinationId',label:'Destination ID',kind:'uuid'},
    {key:'vaultId',label:'Vault ID',kind:'uuid'},
    {key:'evidenceId',label:'Evidence ID',kind:'text'}]}], integrations:[]};
  if (path === '/admin-forms/requests') return {requests:[],limit:100};
  const query = new URL('http://localhost'+path).searchParams.get('q') || '';
  if (query === 'error') throw new Error('Synthetic search unavailable');
  if (query === 'empty') return {results:[]};
  return {results:[{id:fixtureId,name:'Synthetic account',label:'Synthetic account'},
    {id:fixtureId,name:'Duplicate fixture',label:'Duplicate fixture'},
    {id:'invalid-id',name:'Invalid UUID fixture',label:'Invalid UUID fixture'}]};
}
</script>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ('/static/branding/korenation_crest.png',
                         '/static/branding/korenation_seal.png',
                         '/static/branding/korelation_logo.png'):
            payload = (ROOT / 'services/crm-portal' / self.path.lstrip('/')).read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'image/png')
            self.end_headers()
            self.wfile.write(payload)
            return
        if self.path in ('/branding', '/branding-login'):
            crm = ROOT / 'services/crm-portal'
            app = Flask(__name__, template_folder=str(crm / 'templates'))
            with app.test_request_context():
                if self.path == '/branding-login':
                    source = ast.parse((crm / 'korenet_auth.py').read_text(encoding='utf-8-sig'))
                    assignment = next(node for node in source.body if isinstance(node, ast.Assign)
                                      and any(isinstance(target, ast.Name) and target.id == '_LOGIN_HTML'
                                              for target in node.targets))
                    html = render_template_string(ast.literal_eval(assignment.value),
                                                  service_name='KoreNation Sovereign CRM', year=2026)
                else:
                    html = render_template('index.html', admin_forms_visible=True)
            payload = html.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Security-Policy', "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; script-src 'none'; connect-src 'none'")
            self.end_headers()
            self.wfile.write(payload)
            return
        template = (ROOT / 'services/crm-portal/templates/operational_forms.html').read_text(encoding='utf-8')
        html = '<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">'
        html += '<title>Local synthetic CRM lookup test</title><style>:root{--bg:#fff;--text:#222;--border:#999;--muted:#555;--accent:#087f78}body{font:16px sans-serif;margin:16px}.topbar-btn{min-height:38px}input,select{padding:8px}</style>'
        html += '<main id="content"></main>' + SCRIPT + template
        html += '<script>operationalForms.render();</script>'
        payload = html.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


HTTPServer(('127.0.0.1', int(sys.argv[1]) if len(sys.argv) > 1 else 8114), Handler).serve_forever()