from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BICEP = ROOT / "infra" / "dns" / "eib-tenant-portal.bicep"


def test_eib_dns_iac_is_fixed_to_the_existing_portal_ingress() -> None:
    source = BICEP.read_text(encoding="utf-8")

    assert "param " not in source
    assert "Microsoft.Network/dnsZones@2023-07-01-preview" in source
    assert "Microsoft.Network/dnsZones/A@2023-07-01-preview" in source
    assert "existing" in source
    assert "name: 'korenet.cloud'" in source
    assert "name: 'eib'" in source
    assert "ipv4Address: '172.191.98.135'" in source
    assert "purpose: 'emirates-islamic-tenant-portal'" in source