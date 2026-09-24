from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_kcm1_and_kcm2_share_crm_payroll_readiness_contract() -> None:
    dashboard = (ROOT / "frontend/src/components/PayrollReadinessDashboard.tsx").read_text(encoding="utf-8")
    nginx = (ROOT / "frontend/nginx.kcm1.conf").read_text(encoding="utf-8")
    control_center = (ROOT / "CardManagementPortal.Module/wwwroot/control-center.html").read_text(encoding="utf-8")
    service = (ROOT / "CardManagementPortal.Module/Services/PayrollReadinessService.cs").read_text(encoding="utf-8")

    assert "/api/kcm2/payroll/readiness-summary" in dashboard
    assert "/api/bff/payroll/readiness-summary" in nginx
    assert "/api/bff/payroll/readiness-summary" in control_center
    assert "api/v1/payroll/roster/export" in service
    assert "api/payroll/benefits/summary" in service
    assert "api/payroll/m365-status" in service
    assert "api/payroll/runs" in service
    assert "employees" not in service.split("return new PayrollReadinessSummary", 1)[1]


def test_kcm2_uses_secret_reference_not_inline_credential() -> None:
    values = (ROOT / "Infrastructure/helm/korenet-umbrella/charts/cardportal/values.yaml").read_text(encoding="utf-8")
    assert "name: CRM_PAYROLL_SERVICE_KEY" in values
    assert "key: CRM_PAYROLL_SERVICE_KEY" in values