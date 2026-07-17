"""
Comprehensive Swagger Documentation Script
1. Add GenerateDocumentationFile to all API .csproj files
2. Add IncludeXmlComments to all Swagger-enabled Program.cs files
3. Auto-generate XML documentation for all undocumented controllers
"""
import os
import re

ROOT = r'C:\Code\KoreNetFinal\KoreNet'
SKIP_DIRS = {'archive', 'obj', 'bin', '.git', 'node_modules', 'test', 'tests', 'Test', 'Tests'}

def find_files(root, pattern, skip_dirs=SKIP_DIRS):
    """Walk directory tree and yield files matching pattern."""
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for f in files:
            if f == pattern or (pattern.startswith('*') and f.endswith(pattern[1:])):
                yield os.path.join(dirpath, f)

def read_file(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as fh:
            return fh.read()
    except Exception as e:
        print(f"  ERROR reading {path}: {e}")
        return None

def write_file(path, content):
    try:
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(content)
        return True
    except Exception as e:
        print(f"  ERROR writing {path}: {e}")
        return False

# ============================================================
# TASK 1: Add GenerateDocumentationFile to .csproj files
# ============================================================
def fix_csproj(path):
    content = read_file(path)
    if content is None:
        return False
    if 'GenerateDocumentationFile' in content:
        return False  # already set
    # Add after first <PropertyGroup> opening
    new = re.sub(
        r'(<PropertyGroup[^>]*>)',
        r'\1\n    <GenerateDocumentationFile>true</GenerateDocumentationFile>\n    <NoWarn>$(NoWarn);1591</NoWarn>',
        content,
        count=1
    )
    if new == content:
        return False
    write_file(path, new)
    return True

# ============================================================
# TASK 2: Add IncludeXmlComments to Program.cs Swagger config
# ============================================================
XML_COMMENTS_SNIPPET = '''
    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
'''

def fix_program_cs(path):
    content = read_file(path)
    if content is None:
        return False
    if 'IncludeXmlComments' in content:
        return False  # already done

    # Pattern 1: simple AddSwaggerGen() — replace with lambda version
    simple_pat = re.compile(
        r'(builder\.Services\.AddSwaggerGen\s*\(\s*\)\s*;)',
        re.DOTALL
    )
    if simple_pat.search(content):
        new = simple_pat.sub(
            'builder.Services.AddSwaggerGen(c =>\n{\n' + XML_COMMENTS_SNIPPET.strip() + '\n});\n',
            content,
            count=1
        )
        write_file(path, new)
        return True

    # Pattern 2: complex AddSwaggerGen(c => { ... }); — insert before closing })
    # Find last c.Something(...) inside the swaggergen lambda and insert after it
    complex_pat = re.compile(
        r'(builder\.Services\.AddSwaggerGen\s*\([^;]+?\})\s*\)\s*;',
        re.DOTALL
    )
    m = complex_pat.search(content)
    if m:
        inner = m.group(0)
        # Insert XML snippet before the closing });
        new_inner = re.sub(
            r'(\})\s*\)\s*;(\s*)$',
            lambda mo: XML_COMMENTS_SNIPPET + mo.group(1) + ');\n',
            inner
        )
        new = content[:m.start()] + new_inner + content[m.end():]
        write_file(path, new)
        return True

    return False

# ============================================================
# TASK 3: Auto-generate XML docs for undocumented controllers
# ============================================================
HTTP_METHOD_PAT = re.compile(
    r'(\[Http(?:Get|Post|Put|Delete|Patch|Head|Options)[^\]]*\])',
    re.IGNORECASE
)

ROUTE_NAME_PAT = re.compile(r'"([^"]+)"')

def infer_description(method_name, http_verb, route):
    """Generate a human-readable description from method name and route."""
    # Convert PascalCase to words
    words = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', method_name)
    words = re.sub(r'(?<=[A-Z])(?=[A-Z][a-z])', ' ', words)
    desc = words.strip()
    return desc

def get_param_description(param_name):
    """Generate a description for a parameter based on its name."""
    name_lower = param_name.lower()
    descriptions = {
        'id': 'The unique identifier',
        'guid': 'The globally unique identifier',
        'request': 'The request payload',
        'model': 'The data model',
        'dto': 'The data transfer object',
        'command': 'The command to execute',
        'query': 'The query parameters',
        'filter': 'Filter criteria',
        'page': 'Page number for pagination',
        'pagesize': 'Number of items per page',
        'skip': 'Number of items to skip',
        'take': 'Number of items to take',
        'token': 'Authentication or session token',
        'userid': 'The user identifier',
        'accountid': 'The account identifier',
        'vaultid': 'The vault identifier',
        'amount': 'The monetary amount',
        'currency': 'The ISO currency code',
        'status': 'The status value',
        'type': 'The type classification',
        'name': 'The name value',
        'email': 'The email address',
        'date': 'The date value',
        'startdate': 'The start date for the range',
        'enddate': 'The end date for the range',
    }
    for key, val in descriptions.items():
        if key in name_lower:
            return val
    return f'The {param_name} parameter'

def add_xml_docs_to_controller(path):
    content = read_file(path)
    if content is None:
        return False, 0

    lines = content.split('\n')
    new_lines = []
    modified = False
    count = 0
    i = 0

    while i < len(lines):
        line = lines[i]
        stripped = stripped_line = line.rstrip()

        # Check if this line has an HTTP method attribute
        if HTTP_METHOD_PAT.search(stripped):
            # Look back to see if there's already a summary comment
            # Check lines above (excluding blank lines and other attributes)
            has_doc = False
            j = len(new_lines) - 1
            while j >= 0:
                prev = new_lines[j].strip()
                if prev.startswith('///'):
                    has_doc = True
                    break
                if prev == '' or prev.startswith('[') or prev.startswith('//'):
                    j -= 1
                    continue
                break

            if not has_doc:
                # Look ahead to find the method signature
                method_line = ''
                k = i + 1
                while k < len(lines) and k < i + 5:
                    next_stripped = lines[k].strip()
                    if next_stripped.startswith('['):
                        k += 1
                        continue
                    # Check for access modifiers and return type
                    if re.search(r'\b(public|private|protected|internal)\b', next_stripped):
                        method_line = next_stripped
                        break
                    k += 1

                # Parse method name and params from signature
                method_name = ''
                params = []
                return_type = 'Task<IActionResult>'

                if method_line:
                    # Extract method name
                    m_name = re.search(r'\b(\w+)\s*\(', method_line)
                    if m_name:
                        method_name = m_name.group(1)
                    # Extract return type
                    m_ret = re.search(r'(?:public|private|protected|internal)\s+(?:async\s+)?(\S+)\s+\w+\s*\(', method_line)
                    if m_ret:
                        return_type = m_ret.group(1)
                    # Extract parameters (handle multi-line signatures)
                    full_sig = method_line
                    kk = k + 1
                    while ')' not in full_sig and kk < min(k + 5, len(lines)):
                        full_sig += ' ' + lines[kk].strip()
                        kk += 1
                    param_match = re.search(r'\(([^)]*)\)', full_sig)
                    if param_match:
                        param_str = param_match.group(1)
                        # Parse individual parameters
                        for param in param_str.split(','):
                            param = param.strip()
                            # Remove attributes like [FromBody], [FromRoute] etc
                            param = re.sub(r'\[[^\]]+\]\s*', '', param)
                            parts = param.strip().split()
                            if len(parts) >= 2:
                                params.append(parts[-1])

                # Get indentation
                indent = re.match(r'^(\s*)', line).group(1)

                # Generate description
                if method_name:
                    desc = infer_description(method_name, '', '')
                else:
                    # Try to get from attribute route
                    route_m = ROUTE_NAME_PAT.search(stripped)
                    desc = f"Endpoint: {route_m.group(1)}" if route_m else "Processes the request"

                # Add XML doc comment
                new_lines.append(f'{indent}/// <summary>')
                new_lines.append(f'{indent}/// {desc}.')
                new_lines.append(f'{indent}/// </summary>')
                for param_name in params:
                    if param_name and not param_name.startswith('//') and re.match(r'^[a-zA-Z_]\w*$', param_name):
                        param_desc = get_param_description(param_name)
                        new_lines.append(f'{indent}/// <param name="{param_name}">{param_desc}.</param>')
                new_lines.append(f'{indent}/// <returns>An IActionResult with the operation result.</returns>')
                new_lines.append(f'{indent}/// <response code="200">Success</response>')
                new_lines.append(f'{indent}/// <response code="400">Bad Request</response>')
                new_lines.append(f'{indent}/// <response code="401">Unauthorized</response>')
                new_lines.append(f'{indent}/// <response code="500">Internal Server Error</response>')

                modified = True
                count += 1

        new_lines.append(line)
        i += 1

    if modified:
        write_file(path, '\n'.join(new_lines))

    return modified, count

# ============================================================
# MAIN
# ============================================================
if __name__ == '__main__':
    import sys

    # --- Task 1: .csproj files ---
    print("=" * 60)
    print("TASK 1: Adding GenerateDocumentationFile to .csproj files")
    print("=" * 60)
    csproj_count = 0
    for path in find_files(ROOT, '*.csproj'):
        if fix_csproj(path):
            csproj_count += 1
            print(f"  Fixed: {os.path.relpath(path, ROOT)}")
    print(f"Total .csproj files updated: {csproj_count}")
    print()

    # --- Task 2: Program.cs Swagger config ---
    print("=" * 60)
    print("TASK 2: Adding IncludeXmlComments to Program.cs files")
    print("=" * 60)
    prog_count = 0
    prog_skip = 0
    for path in find_files(ROOT, 'Program.cs'):
        content = read_file(path)
        if content is None:
            continue
        if 'AddSwaggerGen' not in content:
            continue
        if fix_program_cs(path):
            prog_count += 1
            print(f"  Fixed: {os.path.relpath(path, ROOT)}")
        else:
            prog_skip += 1
    print(f"Total Program.cs files updated: {prog_count} (skipped {prog_skip} already done)")
    print()

    # --- Task 3: Controller XML docs ---
    print("=" * 60)
    print("TASK 3: Adding XML docs to undocumented controllers")
    print("=" * 60)
    ctrl_files = 0
    ctrl_methods = 0
    for path in find_files(ROOT, '*.cs'):
        if 'Controller' not in os.path.basename(path):
            continue
        content = read_file(path)
        if content is None:
            continue
        if 'ControllerBase' not in content and '[ApiController]' not in content:
            continue
        if not HTTP_METHOD_PAT.search(content):
            continue
        modified, count = add_xml_docs_to_controller(path)
        if modified:
            ctrl_files += 1
            ctrl_methods += count
            print(f"  Documented {count} methods: {os.path.relpath(path, ROOT)}")
    print(f"Total controller files updated: {ctrl_files}, methods documented: {ctrl_methods}")
    print()
    print("DONE.")
