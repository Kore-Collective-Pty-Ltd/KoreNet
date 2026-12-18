"""Bind offline-authored main-pool plans. No SQL parser or dialect conversion."""

from __future__ import annotations

import json
from pathlib import Path
import re

from sqlserver_store import bind_values

CATALOG = json.loads(Path(__file__).with_name('main_pool_catalog.json').read_text(encoding='utf-8'))
PARAMETER = re.compile(r'__crm_parameter_(\d+)__')
REPORT = json.loads(Path(__file__).with_name('main_pool_port_report.json').read_text(encoding='utf-8'))
DISABLED_OWNERS = {item['owner'] for item in REPORT['refused']}


def require_main_owner(owner):
    if owner in DISABLED_OWNERS:
        reasons = '; '.join(item['reason'] for item in REPORT['refused'] if item['owner'] == owner)
        raise RuntimeError(f'CRM SQL Server owner {owner} is disabled: {reasons}')


def refuse_main_query(plan_id, values=()):
    raise RuntimeError(f'CRM SQL Server query {plan_id} is disabled: see main_pool_port_report.json for the required authored contract')


def _fragment(value, mode):
    fragments = mode['fragments']
    if value == '' and mode['kind'] in {'set', 'optional'}:
        return '', set()
    if value in fragments:
        item = fragments[value]
        return item['sql'], set(item['arrays'])
    separator = ' AND ' if mode['kind'] == 'where' else ', '
    remaining = value
    rendered = []
    arrays = set()
    keys = sorted(fragments, key=len, reverse=True)
    while remaining:
        matched = next((key for key in keys if remaining == key or remaining.startswith(key + separator)), None)
        if matched is None:
            raise ValueError('Unregistered CRM SQL fragment')
        item = fragments[matched]
        rendered.append(item['sql'])
        arrays.update(item['arrays'])
        remaining = remaining[len(matched):]
        if remaining:
            remaining = remaining[len(separator):]
    return separator.join(rendered), arrays


def main_query(plan_id, holes, values):
    plan = CATALOG[plan_id]
    if len(holes) != len(plan['holes']):
        raise ValueError('CRM SQL template arity mismatch')
    identifiers = plan.get('identifierSets')
    if identifiers and [holes[index] for index in identifiers['slots']] not in identifiers['allowed']:
        raise ValueError('CRM SQL table/column combination outside authored allow-list')
    sql = plan['sql']
    arrays = set(plan['arrays'])
    for index, (value, mode) in enumerate(zip(holes, plan['holes'])):
        kind = mode['kind']
        if kind == 'ordinal':
            if type(value) is not int or not 1 <= value <= len(values):
                raise ValueError('CRM SQL parameter ordinal outside supplied values')
            sql = sql.replace(f'__crm_ordinal_{index}__', f'__crm_parameter_{value}__')
            continue
        if kind in {'where', 'set', 'optional'}:
            rendered, extra_arrays = _fragment(value, mode)
            arrays.update(extra_arrays)
        elif kind in {'identifier', 'columns'}:
            columns = value.split(',') if kind == 'columns' else [value]
            if not columns or any(column not in mode['allowed'] for column in columns):
                raise ValueError('CRM SQL identifier outside authored allow-list')
            rendered = ', '.join('[' + column + ']' for column in columns)
        else:
            raise ValueError('Unknown CRM SQL template slot')
        sql = sql.replace(f'__crm_hole_{index}__', rendered)
    order = []

    def parameter(match):
        ordinal = int(match.group(1)) - 1
        if not 0 <= ordinal < len(values):
            raise ValueError('CRM SQL binding outside supplied values')
        order.append(ordinal)
        return '?'

    sql = PARAMETER.sub(parameter, sql)
    if re.search(r'__crm_(?:hole|ordinal|parameter)_', sql):
        raise ValueError('Unresolved CRM SQL template token')
    return (sql, *bind_values(values, order, arrays))