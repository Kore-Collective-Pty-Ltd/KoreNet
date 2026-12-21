import sqlite3
from pathlib import Path

import yaml

SERVICE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVICE_ROOT.parents[1]


def _deployment_and_ingress():
    documents = list(
        yaml.safe_load_all((SERVICE_ROOT / "k8s.yaml").read_text(encoding="utf-8"))
    )
    deployment = next(
        doc for doc in documents if doc and doc.get("kind") == "Deployment"
    )
    ingress = next(doc for doc in documents if doc and doc.get("kind") == "Ingress")
    return deployment, ingress


def test_korebank_is_the_only_public_hostname():
    _, ingress = _deployment_and_ingress()
    assert [rule["host"] for rule in ingress["spec"]["rules"]] == [
        "korebank.korenet.cloud"
    ]
    assert [host for tls in ingress["spec"]["tls"] for host in tls["hosts"]] == [
        "korebank.korenet.cloud"
    ]


def test_korebank_has_standalone_identity_and_navigation():
    source = (SERVICE_ROOT / "app.py").read_text(encoding="utf-8")
    auth_source = (SERVICE_ROOT / "korenet_auth.py").read_text(encoding="utf-8")

    assert 'service_name="KoreBank"' in source
    assert 'brand_name="KoreNation"' in source
    assert 'tagline="Your money, clearly connected"' in source
    assert 'login_template=KOREBANK_AUTH_TEMPLATE' in source
    assert 'data-korebank-surface="independent-v2"' in source
    assert '<title>KoreNation Sovereign — KoreBank Sign in</title>' in source
    assert 'src="/static/branding/korelation_logo.png" alt="KoreNation logo"' in source
    assert '<strong>Live</strong>' not in source
    assert 'src="/static/branding/korenation_crest.png" alt="KoreNation crest"' in source
    assert 'src="/static/branding/korenation_seal.png" alt="KoreNation seal"' in source
    assert '<h1>KoreNation</h1><small>Sovereign · KoreBank</small>' in source
    assert "CRM Banking" not in source
    assert ">CRM<" not in source
    assert '"service": "banking-portal"' not in source
    assert '"source":    "banking-portal"' not in source
    assert '"service": "korebank-portal"' in source
    assert "<title>KoreNet Banking" not in source
    assert '<div class="korenet-brand">KORENET</div>' not in source
    assert "login_template: str | None = None" in auth_source
    assert "login_template or _LOGIN_HTML" in auth_source

    sidebar = source.split('_SIDEBAR = """', 1)[1].split('</details>"""', 1)[0]
    assert 'aria-label="Primary navigation"' in sidebar
    assert '{% for item in primary_navigation %}' in sidebar
    assert '{% for item in context_navigation %}' in sidebar
    assert 'aria-current="page"' in sidebar
    assert "vault.korenet.cloud" not in sidebar
    assert "koresafe.korenet.cloud" not in sidebar
    assert "korevault.korenet.cloud" not in sidebar


def test_manifest_uses_dedicated_korebank_image():
    deployment, _ = _deployment_and_ingress()
    image = deployment["spec"]["template"]["spec"]["containers"][0]["image"]
    assert image.startswith("korenetsacr.azurecr.io/korebank-portal@sha256:")
    assert len(image.rsplit("@sha256:", 1)[1]) == 64
    assert ":latest" not in image
    assert "/banking-portal:" not in image


def test_manifest_wires_mandatory_secrets():
    deployment, _ = _deployment_and_ingress()
    environment = {
        item["name"]: item
        for item in deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    }
    assert environment["BANKING_AUTHORIZED_EMAILS"]["value"] == "@korenet.cloud"
    assert "BANKING_WHITELISTED_IPS" not in environment
    assert environment["SERVICE_BUS_CONNECTION_STRING"]["valueFrom"][
        "secretKeyRef"
    ] == {"name": "korenet-secrets", "key": "SERVICE_BUS_CONNECTION_STRING"}
    assert environment["TEAMS_WEBHOOK_URL"]["valueFrom"]["secretKeyRef"] == {
        "name": "benjii-teams",
        "key": "TEAMS_WEBHOOK_URL",
    }
    assert environment["AUTH_SESSION_SECRET"]["valueFrom"]["secretKeyRef"] == {
        "name": "korenet-portal-auth",
        "key": "AUTH_SESSION_SECRET",
    }


def test_user_submission_creates_review_without_ledger_execution():
    source = (SERVICE_ROOT / "app.py").read_text(encoding="utf-8")
    controller = (
        REPO_ROOT
        / "KoreNet.API"
        / "Controllers"
        / "CoreLedgerAccountsController.BankingBff.cs"
    ).read_text(encoding="utf-8")

    assert "_api_get_optional" not in source
    assert "SUBMIT FOR REVIEW" in source
    assert "_api.post(" in source
    assert "CreateKoreBankTransferReviewAsync" in controller
    assert "approvalBand = review.ApprovalBand" in controller
    assert "requiredApprovalCount = review.RequiredApprovalCount" in controller
    assert "Value band:" in source
    assert "Additional human approvals:" in source
    assert "INSERT INTO ledger_finality.transactions" not in controller
    assert "financialExecution = false" in controller
    assert "Decimal(amount_text)" in source
    assert '"amount": format(amount, "f")' in source
    assert "amount = float(amount_text)" not in source
    assert "register_apex_elite" not in source
    assert "register_ux" not in source
    assert "KoreObservability" not in source


def test_portal_read_routes_exist_in_the_backend_controller():
    route_source = (SERVICE_ROOT / "api_routes.py").read_text(encoding="utf-8")
    controller = (
        REPO_ROOT
        / "KoreNet.API"
        / "Controllers"
        / "CoreLedgerAccountsController.BankingBff.cs"
    ).read_text(encoding="utf-8")

    for route in (
        "/api/banking/accounts",
        "/api/banking/transactions",
        "/api/banking/cards",
        "/api/payment-rails",
        "/api/currencies",
        "/api/banking/fx/rates",
        "/api/banking/fx/convert",
    ):
        assert route in route_source
        assert route.lstrip("/") in controller

    assert 'PIPELINE_PROJECT = "/api/v1/pipeline-project"' in route_source
    assert (
        'PAYROLL_READINESS = "/api/korenet/orchestrator/kcm1-go-live/health"'
        in route_source
    )


def test_customer_reads_never_treat_missing_email_as_global_scope():
    controller = (
        REPO_ROOT
        / "KoreNet.API"
        / "Controllers"
        / "CoreLedgerAccountsController.BankingBff.cs"
    ).read_text(encoding="utf-8")

    assert "@email = '' OR" not in controller
    customer_reads = controller.split(
        "var normalizedEmail = NormalizeBankingEmail(email);"
    )[1:]
    assert len(customer_reads) == 6
    for body in customer_reads:
        before_connection = body.split("OpenFabricConnection()", 1)[0]
        assert "string.IsNullOrWhiteSpace(normalizedEmail)" in before_connection
        assert 'return BadRequest(new { error = "email_required", correlationId });' in before_connection


def test_card_records_require_recorded_email_not_inferred_identity():
    controller = (
        REPO_ROOT
        / "KoreNet.API"
        / "Controllers"
        / "CoreLedgerAccountsController.BankingBff.cs"
    ).read_text(encoding="utf-8")
    predicate = controller.split('FROM "CardRecords" cr', 1)[1].split(
        ") cards", 1
    )[0].strip()
    with sqlite3.connect(":memory:") as database:
        database.create_function(
            "split_part", 3, lambda value, separator, index: value.split(separator)[index - 1]
        )
        database.execute(
            'CREATE TABLE "CardRecords" ("Id" INTEGER, "CardholderEmail" TEXT, "CardholderName" TEXT)'
        )
        database.executemany(
            'INSERT INTO "CardRecords" VALUES (?, ?, ?)',
            [
                (1, "alex@korenet.cloud", "Recorded holder"),
                (2, "ALEX@KORENET.CLOUD", "Recorded holder"),
                (3, "alex@korecollective.co.za", "Different identity"),
                (4, "other@example.test", "Alex Example"),
                (5, None, "Alex Example"),
            ],
        )
        query = 'SELECT cr."Id" FROM "CardRecords" cr ' + predicate + ' ORDER BY cr."Id"'
        assert database.execute(query, {"email": "alex@korenet.cloud"}).fetchall() == [(1,), (2,)]
        assert database.execute(query, {"email": "alex@korecollective.co.za"}).fetchall() == [(3,)]
        assert database.execute(query, {"email": ""}).fetchall() == []


def test_customer_ledger_routes_do_not_query_global_transactions():
    controller = (
        REPO_ROOT
        / "KoreNet.API"
        / "Controllers"
        / "CoreLedgerAccountsController.BankingBff.cs"
    ).read_text(encoding="utf-8")
    for method, resource in (
        ("BankingTransactionsByEmail", "transactions"),
        ("BankingStatements", "statements"),
    ):
        body = controller.split(f"public async Task<IActionResult> {method}(", 1)[1]
        body = body.split(f'CustomerLedgerScopeUnavailableAsync("{resource}", correlationId);', 1)
        assert len(body) == 2
        assert "OpenFabricConnection" not in body[0]
        assert "ledger_finality.transactions" not in body[0]


def test_manifest_targets_live_gateway_and_dependency_readiness():
    deployment, _ = _deployment_and_ingress()
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    environment = {item["name"]: item for item in container["env"]}
    assert environment["KORENET_API_URL"]["value"] == (
        "http://korenet-api-sovgw.default.svc.cluster.local:8080"
    )
    assert container["readinessProbe"]["httpGet"]["path"] == "/health/ready"


def test_public_capability_contract_includes_new_read_only_views():
    source = (SERVICE_ROOT / "app.py").read_text(encoding="utf-8")

    for capability in (
        '"payroll-readiness.read"',
        '"pipeline-project.read"',
    ):
        assert capability in source
    for route in ('"/payroll-readiness"', '"/pipeline-project"'):
        assert route in source


def test_mobile_layout_removes_fixed_sidebar_and_horizontal_overflow():
    source = (SERVICE_ROOT / "app.py").read_text(encoding="utf-8")

    assert "@media (max-width:720px)" in source
    assert ".primary-nav{{display:flex;flex-wrap:wrap;" in source
    assert ".module-menu{{float:none;width:100%;min-height:0;" in source
    assert "position:fixed;left:0" not in source
    assert "margin-left:220px" not in source
    assert ".col2{{grid-template-columns:minmax(0,1fr)}}" in source


def test_pipeline_project_binds_bank_to_crm_and_kcm():
    pipeline = yaml.safe_load(
        (REPO_ROOT / "config" / "pipeline-project-domain-map.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert pipeline["ownership"]["KoreBank"] == [
        "CRM",
        "KCM1",
        "KCM2",
        "Trading",
        "NCD",
    ]
    assert pipeline["ownership"]["Cards"] == ["CRM"]
    assert pipeline["packages"]["payroll_website_korebank_cloud"]["owningDomains"] == [
        "CRM",
        "KCM1",
        "KCM2",
        "Trading",
        "NCD",
    ]
