"""Regression tests for immutable image build inputs and TLS safety gates.

These tests do not access Azure, banks or Kubernetes. Full image-build tests
run in the companion GitHub Actions workflow.
"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CiBuildAndTlsContracts(unittest.TestCase):
    def read(self, path: str) -> str:
        return (ROOT / path).read_text(encoding="utf-8")

    def test_sentinel_image_has_repo_root_context_and_shared_library(self):
        workflow = self.read(".github/workflows/sentinel-omniview-console-ci.yml")
        docker = self.read("services/sentinel-omniview/Dockerfile")
        csproj = (
            ROOT
            / "services/sentinel-omniview/src/Sentinel.OmniView.Console/Sentinel.OmniView.Console.csproj"
        )
        relative = "../../../../KoreNet.Common/KoreNet.Common.csproj"
        shared = (csproj.parent / relative).resolve()
        self.assertTrue(
            shared.is_file(), "Sentinel's shared project reference must exist"
        )
        self.assertIn(
            'docker build -f services/sentinel-omniview/Dockerfile -t "$IMAGE_FULL" .',
            workflow,
        )
        self.assertIn(
            "COPY KoreNet.Common/KoreNet.Common.csproj KoreNet.Common/", docker
        )
        self.assertIn("COPY KoreNet.Common/ KoreNet.Common/", docker)
        self.assertIn("COPY Directory.Build.props", docker)
        self.assertIn("dotnet publish services/sentinel-omniview/src/", docker)
        self.assertLess(
            docker.index("COPY KoreNet.Common/ KoreNet.Common/"),
            docker.index("dotnet restore"),
        )
        self.assertLess(docker.index("dotnet restore"), docker.index("dotnet publish"))
        ignore = self.read(".dockerignore")
        self.assertGreater(
            ignore.rindex("KoreNet.Common/**/obj"),
            ignore.rindex("!KoreNet.Common/**"),
        )

    def test_azure_sql_acr_context_includes_repo_root_projects(self):
        workflow = self.read(".github/workflows/omega-certification-cicd.yml")
        docker = self.read("src/KoreNet.AzureSql.Host/Dockerfile")
        self.assertIn(
            "--file src/KoreNet.AzureSql.Host/Dockerfile \\\n            .",
            workflow,
        )
        for name in (
            "src/KoreNet.AzureSql.Host/KoreNet.AzureSql.Host.csproj",
            "KoreNet.OmegaEngine/KoreNet.OmegaEngine.csproj",
            "Directory.Build.props",
            "Directory.Build.targets",
            "Directory.Packages.props",
        ):
            self.assertTrue((ROOT / name).is_file(), name)
            self.assertIn(name, docker)

    def test_tls_fullchain_from_pfx_and_fail_closed_preflight(self):
        tls = self.read(".github/workflows/korenetcloudtls.yml")
        self.assertIn("openssl pkcs12 -in cert.pfx -cacerts -nokeys", tls)
        self.assertIn("cat leaf.crt chain.crt > tls.crt", tls)
        self.assertNotIn("cp complete_chain.crt tls.crt", tls)
        self.assertIn("openssl x509 -in tls.crt -pubkey -noout", tls)
        self.assertIn("openssl pkey -in tls.key -pubout", tls)
        self.assertIn("openssl x509 -in leaf.crt -checkend 86400", tls)
        self.assertIn("certificate SAN does not cover korenet.cloud", tls)
        self.assertIn("kubectl create secret tls tls-preflight", tls)
        self.assertLess(
            tls.index("kubectl create secret tls tls-preflight"),
            tls.index("      - name: Create/Update TLS secret in each namespace"),
        )


if __name__ == "__main__":
    unittest.main()
