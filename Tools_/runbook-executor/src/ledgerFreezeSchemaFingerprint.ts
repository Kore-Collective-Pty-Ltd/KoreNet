import type { PoolClient } from 'pg';
import { z } from 'zod';
import { hashApprovalParameters } from './approvalEnvelope';

const maximumRows = 2048;
export const LEDGER_FREEZE_CATALOG_VERSION = 2;
const catalogRow = z.object({ kind: z.string().min(1), identity: z.string().min(1), definition: z.string() }).strict();

export const ledgerFreezeCatalogSql = `
WITH target_relations AS (
  SELECT relation.*, namespace.nspname,
    format('%I.%I', namespace.nspname, relation.relname) AS qualified_name
  FROM pg_catalog.pg_class relation
  JOIN pg_catalog.pg_namespace namespace ON namespace.oid = relation.relnamespace
  WHERE (namespace.nspname = $1 AND relation.relkind IN ('r','p','v','m','f','S'))
     OR (namespace.nspname = $2 AND relation.relname IN ($3,$4))
     OR (relation.relkind = 'S' AND EXISTS (
       SELECT 1 FROM pg_catalog.pg_depend dependency
       JOIN pg_catalog.pg_class parent ON parent.oid = dependency.refobjid
       JOIN pg_catalog.pg_namespace parent_namespace ON parent_namespace.oid = parent.relnamespace
       WHERE dependency.classid = 'pg_catalog.pg_class'::regclass
         AND dependency.refclassid = 'pg_catalog.pg_class'::regclass
         AND dependency.objid = relation.oid AND dependency.deptype IN ('a','i')
         AND parent_namespace.nspname = $2 AND parent.relname IN ($3,$4)
     ))
), metadata AS (
  SELECT 'schema' AS kind, namespace.nspname AS identity,
    jsonb_build_object('owner',pg_get_userbyid(namespace.nspowner),'acl',namespace.nspacl::text)::text AS definition
  FROM pg_catalog.pg_namespace namespace WHERE namespace.nspname IN ($1,$2)
  UNION ALL
  SELECT 'default_acl',
    jsonb_build_array(pg_get_userbyid(default_acl.defaclrole),
      CASE WHEN default_acl.defaclnamespace=0 THEN NULL ELSE namespace.nspname END,
      default_acl.defaclobjtype)::text,
    jsonb_build_object('owner',pg_get_userbyid(default_acl.defaclrole),
      'schema',CASE WHEN default_acl.defaclnamespace=0 THEN NULL ELSE namespace.nspname END,
      'objectType',default_acl.defaclobjtype,'acl',default_acl.defaclacl::text)::text
  FROM pg_catalog.pg_default_acl default_acl
  LEFT JOIN pg_catalog.pg_namespace namespace ON namespace.oid=default_acl.defaclnamespace
  WHERE default_acl.defaclnamespace=0 OR namespace.nspname IN ($1,$2)
  UNION ALL
  SELECT 'relation', qualified_name,
    jsonb_build_object('kind',relkind,'persistence',relpersistence,'rls',relrowsecurity,
      'forceRls',relforcerowsecurity,'owner',pg_get_userbyid(relowner),'acl',relacl::text,
      'options',reloptions,'replicaIdentity',relreplident)::text FROM target_relations
  UNION ALL
  SELECT 'column', relation.qualified_name || '.' || quote_ident(attribute.attname),
    jsonb_build_object('position',attribute.attnum,'type',format_type(attribute.atttypid,attribute.atttypmod),
      'notNull',attribute.attnotnull,'identity',attribute.attidentity,'generated',attribute.attgenerated,
      'default',pg_get_expr(default_value.adbin,default_value.adrelid),
      'acl',attribute.attacl::text)::text
  FROM target_relations relation JOIN pg_catalog.pg_attribute attribute ON attribute.attrelid=relation.oid
  LEFT JOIN pg_catalog.pg_attrdef default_value ON default_value.adrelid=relation.oid AND default_value.adnum=attribute.attnum
  WHERE attribute.attnum>0 AND NOT attribute.attisdropped
  UNION ALL
  SELECT 'constraint', relation.qualified_name || '.' || quote_ident(constraint_row.conname),
    jsonb_build_object('definition',pg_get_constraintdef(constraint_row.oid,true),
      'validated',constraint_row.convalidated,'deferrable',constraint_row.condeferrable,
      'deferred',constraint_row.condeferred)::text
  FROM target_relations relation JOIN pg_catalog.pg_constraint constraint_row ON constraint_row.conrelid=relation.oid
  UNION ALL
  SELECT 'index', relation.qualified_name || '.' || quote_ident(index_relation.relname),
    jsonb_build_object('definition',pg_get_indexdef(index_row.indexrelid),
      'valid',index_row.indisvalid,'ready',index_row.indisready)::text
  FROM target_relations relation JOIN pg_catalog.pg_index index_row ON index_row.indrelid=relation.oid
  JOIN pg_catalog.pg_class index_relation ON index_relation.oid=index_row.indexrelid
  UNION ALL
  SELECT 'trigger', relation.qualified_name || '.' || quote_ident(trigger_row.tgname),
    jsonb_build_object('definition',pg_get_triggerdef(trigger_row.oid,true),
      'enabled',trigger_row.tgenabled,'internal',trigger_row.tgisinternal)::text
  FROM target_relations relation JOIN pg_catalog.pg_trigger trigger_row ON trigger_row.tgrelid=relation.oid
  UNION ALL
  SELECT 'function', format('%I.%I(%s)',namespace.nspname,procedure.proname,pg_get_function_identity_arguments(procedure.oid)),
    jsonb_build_object('definition',pg_get_functiondef(procedure.oid),
      'owner',pg_get_userbyid(procedure.proowner),'acl',procedure.proacl::text)::text
  FROM pg_catalog.pg_proc procedure JOIN pg_catalog.pg_namespace namespace ON namespace.oid=procedure.pronamespace
  WHERE procedure.prokind IN ('f','p') AND (namespace.nspname=$1 OR EXISTS (
    SELECT 1 FROM pg_catalog.pg_trigger trigger_row JOIN target_relations relation ON relation.oid=trigger_row.tgrelid
    WHERE trigger_row.tgfoid=procedure.oid
  ))
  UNION ALL
  SELECT 'policy', relation.qualified_name || '.' || quote_ident(policy.polname),
    jsonb_build_object('command',policy.polcmd,'permissive',policy.polpermissive,
      'roles',(SELECT jsonb_agg(CASE WHEN role_id=0 THEN 'PUBLIC' ELSE pg_get_userbyid(role_id) END ORDER BY role_id)
        FROM unnest(policy.polroles) role_id),
      'using',pg_get_expr(policy.polqual,policy.polrelid),'check',pg_get_expr(policy.polwithcheck,policy.polrelid))::text
  FROM target_relations relation JOIN pg_catalog.pg_policy policy ON policy.polrelid=relation.oid
  UNION ALL
  SELECT 'rule', relation.qualified_name || '.' || quote_ident(rule.rulename),
    jsonb_build_object('definition',pg_get_ruledef(rule.oid,true),'enabled',rule.ev_enabled)::text
  FROM target_relations relation JOIN pg_catalog.pg_rewrite rule ON rule.ev_class=relation.oid
  UNION ALL
  SELECT 'sequence', relation.qualified_name,
    jsonb_build_object('type',format_type(sequence.seqtypid,NULL),'start',sequence.seqstart::text,
      'increment',sequence.seqincrement::text,'min',sequence.seqmin::text,'max',sequence.seqmax::text,
      'cache',sequence.seqcache::text,'cycle',sequence.seqcycle)::text
  FROM target_relations relation JOIN pg_catalog.pg_sequence sequence ON sequence.seqrelid=relation.oid
)
SELECT kind, identity, definition FROM metadata ORDER BY kind COLLATE "C", identity COLLATE "C" LIMIT $5`;

export async function fingerprintLedgerFreezeSchema(client: PoolClient): Promise<string> {
  const result = await client.query(ledgerFreezeCatalogSql,
    ['ledger_freeze', 'public', 'ShadowLedgerEntries', 'LedgerFrozenKoreIds', maximumRows + 1]);
  const rows = z.array(catalogRow).max(maximumRows).parse(result.rows);
  const identities = new Set(rows.map(row => `${row.kind}:${row.identity}`));
  if (identities.size !== rows.length) throw new Error('Duplicate catalog identity');
  for (const table of ['public."ShadowLedgerEntries"', 'public."LedgerFrozenKoreIds"']) {
    if (!identities.has(`relation:${table}`)) throw new Error('Required ledger relation missing from catalog');
  }
  rows.sort((left, right) => {
    const leftKey = `${left.kind}:${left.identity}`;
    const rightKey = `${right.kind}:${right.identity}`;
    return leftKey < rightKey ? -1 : leftKey > rightKey ? 1 : 0;
  });
  return hashApprovalParameters({ version: LEDGER_FREEZE_CATALOG_VERSION, scope: 'ledger-freeze-catalog', rows });
}