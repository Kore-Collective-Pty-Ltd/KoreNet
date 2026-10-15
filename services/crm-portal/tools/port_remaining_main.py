"""Port remaining named main-pool connections without touching secondary pools."""

import ast
import json

from port_main_pool import ROOT, METHODS, make_plan, marked_sql


def main():
    path = ROOT / 'app.py'
    source = path.read_text(encoding='utf-8')
    tree = ast.parse(source)
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    report = json.loads((ROOT / 'main_pool_port_report.json').read_text())
    catalog = json.loads((ROOT / 'main_pool_catalog.json').read_text())
    offsets = [0]
    for line in source.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    replacements = []
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute) or call.func.attr not in METHODS or not isinstance(call.func.value, ast.Name) or call.func.value.id != 'crm_conn' or not call.args:
            continue
        if isinstance(call.args[0], ast.Starred):
            continue
        owner = call
        while owner in parents:
            owner = parents[owner]
            if isinstance(owner, (ast.FunctionDef, ast.AsyncFunctionDef)) and owner in tree.body:
                break
        key = 'CRM_REMAINING_' + str(call.lineno)
        evidence = {'line': call.lineno, 'plan': key, 'owner': owner.name, 'method': call.func.attr, 'source': ast.get_source_segment(source, call.args[0]), 'receiver': 'crm_conn'}
        args = ', '.join(ast.get_source_segment(source, arg) for arg in call.args[1:])
        values = '(' + args + (',' if args else '') + ')'
        try:
            query = call.args[0]
            if isinstance(query, ast.Constant):
                sql, arrays = marked_sql(query.value)
                plan, holes = {'sql': sql, 'arrays': arrays, 'holes': []}, []
            else:
                assignments = {node.targets[0].id: node.value for node in ast.walk(owner) if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)}
                plan, holes = make_plan(query, owner, assignments)
            catalog[key] = plan
            report['ported'].append(evidence)
            hole_text = ', '.join(ast.unparse(hole) for hole in holes)
            replacement = f'{ast.unparse(call.func)}(*main_query({key!r}, ({hole_text}{"," if holes else ""}), {values}))'
        except Exception as exc:
            report['refused'].append({**evidence, 'reason': str(exc)})
            replacement = f'refuse_main_query({key!r}, {values})'
        replacements.append((offsets[call.lineno - 1] + call.col_offset, offsets[call.end_lineno - 1] + call.end_col_offset, replacement))
    for start, end, replacement in sorted(replacements, reverse=True):
        source = source[:start] + replacement + source[end:]
    ast.parse(source)
    path.write_text(source, encoding='utf-8', newline='')
    (ROOT / 'main_pool_catalog.json').write_text(json.dumps(catalog, indent=2) + '\n')
    (ROOT / 'main_pool_port_report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: len(value) for key, value in report.items()}))


if __name__ == '__main__':
    main()