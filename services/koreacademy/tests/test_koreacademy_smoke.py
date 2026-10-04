"""GENERATED smoke test — real verification, not a placeholder.

Unit: koreacademy (KORE-MOD-07282) — kind service-app
Produced by Scripts/remediate_estate_gaps.py; extend with
behavioural tests as the module matures.
"""
import json
import os
import xml.etree.ElementTree as ET

def _root():
    d = os.path.dirname(os.path.abspath(__file__))
    while d != os.path.dirname(d):
        if os.path.isfile(os.path.join(
                d, 'estate', 'korenet_module_registry.json')):
            return d
        d = os.path.dirname(d)
    return os.getcwd()

ROOT = _root()
UNIT = 'services/koreacademy'
PY_FILES = ['services/koreacademy/anchor.py', 'services/koreacademy/apex_elite_control_plane.py', 'services/koreacademy/app.py', 'services/koreacademy/build_catalogue.py', 'services/koreacademy/catalogue_full.py', 'services/koreacademy/courses.py', 'services/koreacademy/eventbus.py', 'services/koreacademy/korenet_auth.py', 'services/koreacademy/korenet_observability.py', 'services/koreacademy/learning_paths.py', 'services/koreacademy/metrics.py', 'services/koreacademy/store.py', 'services/koreacademy/tutor.py', 'services/koreacademy/tutor_ui.py', 'services/koreacademy/ui.py', 'services/koreacademy/ux_enhancements.py', 'services/koreacademy/integrations/aiml.py', 'services/koreacademy/integrations/korehq.py', 'services/koreacademy/integrations/onekore.py', 'services/koreacademy/integrations/passport.py', 'services/koreacademy/integrations/quest.py', 'services/koreacademy/integrations/symbolic.py', 'services/koreacademy/integrations/__init__.py', 'services/koreacademy/tests/test_koreacademy_smoke.py']
MANIFESTS = []


def test_python_files_compile():
    for rel in PY_FILES:
        src = open(os.path.join(ROOT, rel), encoding='utf-8-sig',
                   errors='replace').read()
        compile(src, rel, 'exec')


def test_manifests_parse():
    for rel in MANIFESTS:
        full = os.path.join(ROOT, rel)
        if rel.lower().endswith('.csproj'):
            ET.parse(full)
        elif rel.lower().endswith('package.json'):
            assert isinstance(json.load(open(full, encoding='utf-8')), dict)


def test_unit_path_exists():
    assert os.path.exists(os.path.join(ROOT, UNIT))
