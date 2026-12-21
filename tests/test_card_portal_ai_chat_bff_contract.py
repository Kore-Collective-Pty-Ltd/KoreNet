from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = (
    ROOT / "CardManagementPortal.Module" / "Controllers" / "CardPortalBFFController.cs"
)
PROGRAM = ROOT / "CardManagementPortal.Module" / "Program.cs"
AUTH_HANDLER = (
    ROOT / "CardManagementPortal.Module" / "Handlers" / "AuthorizationHeaderHandler.cs"
)
WIDGET = ROOT / "CardManagementPortal.Module" / "wwwroot" / "js" / "kore-chat-widget.js"


def test_card_widget_route_is_owned_by_authenticated_bff():
    controller = CONTROLLER.read_text(encoding="utf-8")

    assert '[HttpPost("v1/agent/chat")]\n    [Authorize]' in controller
    assert '_httpClientFactory.CreateClient("KoreNetAPI")' in controller
    assert 'Request.Headers["X-Correlation-ID"]' in controller
    assert (
        'upstreamRequest.Headers.TryAddWithoutValidation("X-Correlation-ID"'
        in controller
    )
    assert 'error = "message_required"' in controller
    assert 'error = "upstream_unavailable"' in controller
    assert "StatusCodes.Status503ServiceUnavailable" in controller


def test_card_bff_normalizes_supported_api_base_shapes():
    controller = CONTROLLER.read_text(encoding="utf-8")

    assert 'EndsWith("/api/v1"' in controller
    assert 'return new Uri($"{baseUrl}/agent/chat")' in controller
    assert 'EndsWith("/api"' in controller
    assert 'return new Uri($"{baseUrl}/v1/agent/chat")' in controller
    assert 'return new Uri($"{baseUrl}/api/v1/agent/chat")' in controller


def test_card_widget_and_auth_handler_match_bff_contract():
    widget = WIDGET.read_text(encoding="utf-8")
    program = PROGRAM.read_text(encoding="utf-8")
    auth_handler = AUTH_HANDLER.read_text(encoding="utf-8")

    assert "fetch(`${API_BASE}/api/v1/agent/chat`" in widget
    assert "'benjii-prime':" in widget
    assert "window.koreAskBenjii = (message) =>" in widget
    assert "widget.changePersona('benjii-prime')" in widget
    assert "widget.sendMessage()" in widget
    assert "agentId: this.currentPersona" in widget
    assert "correlationId: correlationId" in widget
    assert "Your session expired. Sign in again" in widget
    assert 'AddHttpClient("KoreNetAPI"' in program
    assert 'TryGetValue("korenet_auth"' in auth_handler
    assert 'new AuthenticationHeaderValue("Bearer", sessionToken)' in auth_handler
