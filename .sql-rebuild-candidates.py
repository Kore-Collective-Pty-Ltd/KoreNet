import hashlib
import io
import json
import posixpath
import subprocess
import sys
import tarfile
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

repo = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()
root = repo / ('.sql-rebuild-' + revision[:12] + '-' + uuid.uuid4().hex[:6])
root.mkdir(exist_ok=False)
projects = {
    'bryan-module': ('BRYAN.Module/BRYAN.Module.csproj', 'BRYAN.Module.dll'),
    'sa-payment-visibility': ('KoreNet.SAPaymentVisibility.Module/KoreNet.SAPaymentVisibility.Module.csproj', 'KoreNet.SAPaymentVisibility.Module.dll'),
    'sentinel-api': ('Sentinel/API/SentinelWebApi.csproj', 'SentinelWebApi.dll'),
    'korenet/kore-jpm-ledger-oracle': ('KoreNet.JPM.Totality/kore-jpm-ledger-oracle/kore-jpm-ledger-oracle.csproj', 'kore-jpm-ledger-oracle.dll'),
}

def git(*args):
    return subprocess.check_output(['git', *args], cwd=repo)

def object_bytes(path):
    return git('show', revision + ':' + path)

visited = set()
folders = set()

def visit(project):
    if project in visited:
        return
    visited.add(project)
    directory = posixpath.dirname(project)
    folders.add(directory)
    tree = ET.fromstring(object_bytes(project))
    for node in tree.iter():
        if node.tag.split('}')[-1] == 'ProjectReference':
            target = node.attrib.get('Include', '').replace('\\', '/')
            if '$' in target or '*' in target:
                raise RuntimeError('Dynamic project reference requires review: ' + project)
            visit(posixpath.normpath(posixpath.join(directory, target)))
        if node.tag.split('}')[-1] in {'Compile', 'Content', 'Protobuf', 'EmbeddedResource', 'Import'}:
            target = node.attrib.get('Include', node.attrib.get('Project', '')).replace('\\', '/')
            if target.startswith('../'):
                normalized = posixpath.normpath(posixpath.join(directory, target))
                folders.add(normalized.split('/')[0])

for project, _ in projects.values():
    visit(project)
folders.update({
    'korenet_infrastructure/arming_control_plane',
    'korenet_infrastructure/arming',
    'korenet_infrastructure/persistence',
    'korenet_infrastructure/sovereign/_evidence.py',
})
root_files = git('ls-tree', '--name-only', revision).decode().splitlines()
for name in root_files:
    if name in {'global.json', 'Directory.Packages.props'} or name.lower() == 'nuget.config' or name.startswith('Directory.Build.'):
        folders.add(name)
archive = git('archive', '--format=tar', revision, '--', *sorted(folders))
context = root / 'context'
context.mkdir()
allowed = {'.cs', '.csproj', '.props', '.targets', '.proto', '.json', '.py', '.rego', '.xml', '.config', '.txt', '.yaml', '.yml'}
count = 0
sanitized = []
with tarfile.open(fileobj=io.BytesIO(archive)) as source:
    for member in source.getmembers():
        path = Path(member.name)
        if not member.isfile() or path.is_absolute() or '..' in path.parts:
            continue
        if any(part in {'bin', 'obj', 'logs', 'node_modules', '.git', '__pycache__', 'Properties'} for part in path.parts):
            continue
        if path.suffix.lower() not in allowed and path.name != 'Dockerfile':
            continue
        if path.name.startswith('.env') or path.name.lower().startswith('secrets'):
            continue
        content = source.extractfile(member).read()
        if path.name.startswith('appsettings') and path.suffix == '.json':
            changed = [False]
            def sanitize(value, key=''):
                if isinstance(value, dict):
                    return {k: sanitize(v, key + ':' + k) for k, v in value.items()}
                if isinstance(value, list):
                    return [sanitize(v, key) for v in value]
                sensitive = any(word in key.lower() for word in ('password', 'secret', 'signingkey', 'apikey', 'privatekey', 'connectionstring', 'accesskey', 'token', 'jwt', 'encryption', 'hmackey', 'sharedkey')) or key.lower().endswith(':key')
                if sensitive and isinstance(value, str) and value.strip():
                    changed[0] = True
                    return ''
                return value
            try:
                configuration = sanitize(json.loads(content))
                if changed[0]:
                    content = json.dumps(configuration, indent=2).encode()
                    sanitized.append(member.name)
            except json.JSONDecodeError:
                sanitized.append(member.name + ' (excluded: non-JSON configuration)')
                continue
        destination = context / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        count += 1
recipes = {}
for image, (project, assembly) in projects.items():
    name = image.replace('/', '_')
    dockerfile = context / ('Dockerfile.' + name)
    recipe = '\n'.join([
        'FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build',
        'WORKDIR /src',
        'COPY . .',
        'RUN dotnet restore "' + project + '" --locked-mode',
        'RUN dotnet publish "' + project + '" --no-restore -c Release -o /out /p:UseAppHost=false',
        'FROM mcr.microsoft.com/dotnet/aspnet:10.0',
        'WORKDIR /app',
        'COPY --from=build /out .',
        'ENV ASPNETCORE_URLS=http://+:8080 ASPNETCORE_ENVIRONMENT=Production',
        'EXPOSE 8080',
        'USER app',
        'LABEL org.opencontainers.image.revision="' + revision + '" org.korenet.service="' + image + '"',
        'ENTRYPOINT ["dotnet", "' + assembly + '"]',
        '',
    ])
    dockerfile.write_text(recipe)
    recipes[image] = {'dockerfile': dockerfile.name, 'recipeSha256': hashlib.sha256(recipe.encode()).hexdigest()}
arm_recipe = object_bytes('korenet_infrastructure/arming_control_plane/Dockerfile').decode()
arm_recipe += '\nLABEL org.opencontainers.image.revision="' + revision + '" org.korenet.service="arming-control-plane"\n'
(context / 'Dockerfile.arming-control-plane').write_text(arm_recipe)
recipes['arming-control-plane'] = {'dockerfile': 'Dockerfile.arming-control-plane', 'recipeSha256': hashlib.sha256(arm_recipe.encode()).hexdigest()}
manifest = {'revision': revision, 'context': str(context), 'sourceFiles': count, 'sanitizedConfiguration': sanitized, 'projects': sorted(visited), 'recipes': recipes}
(root / 'build-manifest.json').write_text(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
