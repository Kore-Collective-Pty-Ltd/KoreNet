"""Re-author the catalog from recorded source expressions, not converted calls."""

import ast
import json
import re
from pathlib import Path

from port_main_pool import ROOT, make_plan, marked_sql
from main_overrides import MAIN_SCHEMA, bind_main_schema, override


def main():
    source = (ROOT / 'app.py').read_text(encoding='utf-8')
    tree = ast.parse(source)
    owners = {node.name: node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    constants = {node.targets[0].id: node.value.value for node in tree.body if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)}
    report = json.loads((ROOT / 'main_pool_port_report.json').read_text())
    contract_tables = set(json.loads((ROOT / 'main_schema_contract.json').read_text(encoding='utf-8')))
    catalog = {}
    ported = []
    refused = []
    # CRM_20744 writes crm_payments; its identity key, beneficiary resolution and
    # field targets are owner decisions in CRM_SQL_MAPPING_REVIEW.md.
    schema_requirements = {
        'CRM_20744': 'Owner mapping decisions pending (CRM_SQL_MAPPING_REVIEW.md D5): legacy payment_id identity key, beneficiary_ref resolution, reference/payment_date/notes targets and conflict update policy for crm.crm_payments',
    }
    for item in sorted(report['ported'] + report['refused'], key=lambda item: item['line']):
        key = item.get('plan', 'CRM_' + str(item['line']))
        query = ast.parse('(' + item['source'] + '\n)', mode='eval').body
        if isinstance(query, ast.Name) and query.id in constants:
            query = ast.Constant(constants[query.id])
        owner = owners[item['owner']]
        assignments = {node.targets[0].id: node.value for node in ast.walk(owner) if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)}
        try:
            if key in schema_requirements:
                raise ValueError(schema_requirements[key])
            if override(key) is not None:
                plan, holes = override(key), []
            elif isinstance(query, ast.Constant):
                sql, arrays = marked_sql(query.value)
                plan, holes = {'sql': sql, 'arrays': arrays, 'holes': []}, []
            else:
                plan, holes = make_plan(query, owner, assignments)
            plan = {**plan, 'sql': bind_main_schema(plan['sql'])}
            for index, mode in enumerate(plan['holes']):
                if mode['kind'] == 'identifier' and mode['allowed'] and all(name in contract_tables for name in mode['allowed']):
                    plan['sql'] = re.sub(rf'(?<![\w.]){re.escape(f"__crm_hole_{index}__")}', f'{MAIN_SCHEMA}.__crm_hole_{index}__', plan['sql'])
            for mode in plan['holes']:
                if 'fragments' in mode:
                    mode['fragments'] = {name: {**fragment, 'sql': bind_main_schema(fragment['sql'])} for name, fragment in sorted(mode['fragments'].items())}
            catalog[key] = plan
            ported.append({**{name: value for name, value in item.items() if name != 'reason'}, 'plan': key})
        except Exception as exc:
            refused.append({**item, 'plan': key, 'reason': str(exc)})
    offsets = [0]
    for line in source.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    replacements = []
    refused_keys = {item['plan'] for item in refused}
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call):
            continue
        if isinstance(call.func, ast.Name) and call.func.id == 'refuse_main_query' and call.args[0].value in catalog:
            key = call.args[0].value
            item = next(item for item in ported if item['plan'] == key)
            method = item['method']
            original = ast.parse('(' + item['source'] + '\n)', mode='eval').body
            if catalog[key]['holes']:
                assignments = {node.targets[0].id: node.value for node in ast.walk(owners[item['owner']]) if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)}
                _, holes = make_plan(original, owners[item['owner']], assignments)
            else:
                holes = []
            text = ', '.join(ast.unparse(hole) for hole in holes)
            replacement = f'{item.get("receiver", "conn")}.{method}(*main_query({key!r}, ({text}{"," if holes else ""}), {ast.unparse(call.args[1])}))'
        elif isinstance(call.func, ast.Attribute) and call.args and isinstance(call.args[0], ast.Starred) and isinstance(call.args[0].value, ast.Call) and isinstance(call.args[0].value.func, ast.Name) and call.args[0].value.func.id == 'main_query' and call.args[0].value.args[0].value in refused_keys:
            query_call = call.args[0].value
            replacement = f'refuse_main_query({query_call.args[0].value!r}, {ast.unparse(query_call.args[2])})'
        else:
            continue
        replacements.append((offsets[call.lineno - 1] + call.col_offset, offsets[call.end_lineno - 1] + call.end_col_offset, replacement))
    for start, end, text in sorted(replacements, reverse=True):
        source = source[:start] + text + source[end:]
    updated_tree = ast.parse(source)
    updated_lines = source.splitlines(keepends=True)
    disabled_owners = {item['owner'] for item in refused}
    for owner in updated_tree.body:
        if isinstance(owner, (ast.FunctionDef, ast.AsyncFunctionDef)) and owner.name not in disabled_owners:
            for statement in owner.body:
                if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call) and isinstance(statement.value.func, ast.Name) and statement.value.func.id == 'require_main_owner':
                    updated_lines[statement.lineno - 1] = ''
    for owner in sorted((node for node in updated_tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in disabled_owners), key=lambda node: node.lineno, reverse=True):
        if any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'require_main_owner' for node in owner.body if isinstance(node, ast.Expr) for node in [node.value]):
            continue
        first = owner.body[1] if isinstance(owner.body[0], ast.Expr) and isinstance(owner.body[0].value, ast.Constant) and isinstance(owner.body[0].value.value, str) else owner.body[0]
        updated_lines.insert(first.lineno - 1, ' ' * first.col_offset + f'require_main_owner({owner.name!r})\n')
    source = ''.join(updated_lines)
    source = source.replace('from main_pool_queries import main_query, refuse_main_query\n', 'from main_pool_queries import main_query, refuse_main_query, require_main_owner\n')
    ast.parse(source)
    (ROOT / 'app.py').write_text(source, encoding='utf-8', newline='')
    (ROOT / 'main_pool_catalog.json').write_text(json.dumps(catalog, indent=2) + '\n')
    report.update(ported=ported, refused=refused)
    (ROOT / 'main_pool_port_report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: len(value) for key, value in report.items()}))


if __name__ == '__main__':
    main()