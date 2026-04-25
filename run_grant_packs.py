"""Generate KoreNation-branded sovereign grant binder packs for all 54 African nations."""
import sys, json
sys.path.insert(0, '.')

from korenet_infrastructure.sovereign.binder_generator import SovereignBinderGenerator

print("Initializing SovereignBinderGenerator (KoreNation Branded)...")
binder = SovereignBinderGenerator(output_dir="sovereign_binder_output_branded")
binder.initialize()
print("Initialized. Generating all grant packs...")

result = binder.generate_all()

print(f"\n=== GRANT PACK GENERATION COMPLETE ===")
print(f"Generated : {result['generated']}")
print(f"Errors    : {result['errors']}")
print(f"Timestamp : {result['generated_at']}")
print(f"\nFiles:")
for f in result['files']:
    print(f"  {f}")
if result['error_details']:
    print(f"\nErrors:")
    for e in result['error_details']:
        print(f"  {e}")
print(f"\nLock status:")
print(json.dumps(result['locks'], indent=2, default=str))
