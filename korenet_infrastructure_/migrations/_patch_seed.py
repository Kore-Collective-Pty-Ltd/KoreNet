src = open('/tmp/seed_ncd.py').read()
src = src.replace(
    "sys.path.insert(0, r'C:\\Code\\KoreNetFinal\\KoreNet')",
    "sys.path.insert(0, '/tmp')"
)
src = src.replace(
    'from korenet_infrastructure.sovereign.ncd_registry import NCDRegistry',
    'from ncd_registry import NCDRegistry'
)
open('/tmp/seed_run.py', 'w').write(src)
print('patched ok, lines:', src.count('\n'))
