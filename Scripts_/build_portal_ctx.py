"""Build a minimal ACR context for NCD and CRM portals."""
import os, shutil, sys

ROOT = os.getcwd()

def copy_dir(src, dst):
    """Copy directory, skipping __pycache__ and .pyc files."""
    if not os.path.exists(src):
        print(f"  SKIP (not found): {src}")
        return
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(
        src, dst,
        ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.korenet-env', 'korenet-env', 'node_modules', '*.tar.gz'),
    )

def copy_file(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(src):
        shutil.copy2(src, dst)
    else:
        print(f"  SKIP (not found): {src}")

def build_ncd_ctx():
    ctx = '.tmp/ncd-ctx-archive'
    if os.path.exists(ctx):
        shutil.rmtree(ctx)
    os.makedirs(ctx)

    copy_dir('services/ncd-portal',   f'{ctx}/services/ncd-portal')
    copy_dir('services/shared',       f'{ctx}/services/shared')
    copy_dir('assets',                f'{ctx}/assets')
    copy_dir('config/banks',          f'{ctx}/config/banks')
    copy_dir('registries',            f'{ctx}/registries')
    copy_dir('Tools',                 f'{ctx}/Tools')

    mb = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(ctx) for f in fs) / 1024**2
    print(f"NCD context: {ctx}  ({mb:.1f} MB)")
    return ctx

def build_crm_ctx():
    ctx = '.tmp/crm-ctx-archive'
    if os.path.exists(ctx):
        shutil.rmtree(ctx)
    os.makedirs(ctx)

    copy_dir('services/crm-portal',   f'{ctx}/services/crm-portal')
    copy_dir('services/shared',       f'{ctx}/services/shared')

    mb = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(ctx) for f in fs) / 1024**2
    print(f"CRM context: {ctx}  ({mb:.1f} MB)")
    return ctx

if __name__ == '__main__':
    ncd = build_ncd_ctx()
    crm = build_crm_ctx()
    print(f"\nncd_ctx={ncd}")
    print(f"crm_ctx={crm}")
