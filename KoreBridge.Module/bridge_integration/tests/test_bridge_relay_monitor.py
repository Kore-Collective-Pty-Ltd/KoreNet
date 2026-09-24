"""Tests for Bridge Relay Monitor"""

import json
import os
from unittest.mock import Mock, patch

import pytest
from bridge_relay_monitor import BridgeRelayMonitor


class TestBridgeRelayMonitor:
    """Test suite for BridgeRelayMonitor class"""

    @pytest.fixture
    def monitor(self):
        """Create monitor instance for tests"""
        current_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        config_file = os.path.join(current_dir, "bridge_config.json")
        return BridgeRelayMonitor(config_file)

    def test_monitor_initialization(self, monitor):
        """Test that monitor initializes correctly"""
        assert monitor.config is not None
        assert "bitcoin_node" in monitor.config
        assert "kore_router" in monitor.config
        assert "bridge_relayd" in monitor.config
        assert monitor.health_status == {}
        assert monitor.performance_metrics == []

    def test_load_config(self, monitor):
        """Test that configuration is loaded correctly"""
        assert (
            monitor.config["bitcoin_node"]["health_endpoint"]
            == "http://localhost:8332/health"
        )
        assert monitor.config["bitcoin_node"]["polling_interval"] == 30
        assert (
            monitor.config["kore_router"]["health_endpoint"]
            == "http://api.korenet.cloud/health"
        )
        assert monitor.config["kore_router"]["polling_interval"] == 15
        assert (
            monitor.config["bridge_relayd"]["health_endpoint"]
            == "http://localhost:9090/health"
        )
        assert monitor.config["bridge_relayd"]["polling_interval"] == 10

    @patch("bridge_relay_monitor.requests")
    def test_check_service_health_success(self, mock_requests, monitor):
        """Test successful health check"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_requests.get.return_value = mock_response

        result = monitor._check_service_health(
            "test_service", "http://api.korenet.cloud/health"
        )

        assert result["status"] == "healthy"
        assert "response_time_ms" in result
        assert "timestamp" in result

    @patch("bridge_relay_monitor.requests")
    def test_check_service_health_http_error(self, mock_requests, monitor):
        """Test health check with HTTP error"""
        mock_response = Mock()
        mock_response.status_code = 500
        mock_requests.get.return_value = mock_response

        result = monitor._check_service_health(
            "test_service", "http://api.korenet.cloud/health"
        )

        assert result["status"] == "unhealthy"
        assert "HTTP 500" in result["error"]
        assert "timestamp" in result

    @patch("bridge_relay_monitor.requests")
    def test_check_service_health_connection_error(self, mock_requests, monitor):
        """Test health check with connection error"""
        mock_requests.get.side_effect = ConnectionError("Connection refused")

        result = monitor._check_service_health(
            "test_service", "http://api.korenet.cloud/health"
        )

        assert result["status"] == "unhealthy"
        assert "Connection refused" in result["error"]
        assert "timestamp" in result

    @patch("bridge_relay_monitor.requests")
    def test_monitor_services(self, mock_requests, monitor):
        """Test monitoring all services"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_requests.get.return_value = mock_response

        monitor.monitor_services()

        assert "bitcoin_node" in monitor.health_status
        assert "kore_router" in monitor.health_status
        assert "bridge_relayd" in monitor.health_status

    def test_check_polling_activity(self, monitor):
        """Test checking polling activity"""
        result = monitor.check_polling_activity()

        assert "bitcoin_polling" in result
        assert "kore_polling" in result

        # Both should be active in test scenario
        assert result["bitcoin_polling"]["status"] == "active"
        assert result["kore_polling"]["status"] == "active"

    def test_verify_polling_activity_within_tolerance(self, monitor):
        """Test polling activity verification within tolerance"""
        result = monitor._verify_polling_activity(30, "test_polling")

        assert result["status"] == "active"
        assert result["within_tolerance"] is True
        assert "last_activity" in result

    @patch("bridge_relay_monitor.requests")
    def test_generate_monitoring_report_healthy(self, mock_requests, monitor):
        """Test generating report with healthy services"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_requests.get.return_value = mock_response

        monitor.monitor_services()
        report = monitor.generate_monitoring_report()

        assert "timestamp" in report
        assert "health_status" in report
        assert "polling_status" in report
        assert report["overall_status"] == "healthy"
        assert "performance_metrics" in report

    @patch("bridge_relay_monitor.requests")
    def test_generate_monitoring_report_degraded(self, mock_requests, monitor):
        """Test generating report with unhealthy services"""
        mock_requests.get.side_effect = ConnectionError("Connection refused")

        monitor.monitor_services()
        report = monitor.generate_monitoring_report()

        assert report["overall_status"] == "degraded"
        assert "unhealthy_services" in report
        assert len(report["unhealthy_services"]) > 0

    def test_monitor_without_requests_module(self, monitor):
        """Test monitoring when requests module is not available"""
        with patch("bridge_relay_monitor.requests", None):
            result = monitor._check_service_health(
                "test_service", "http://api.korenet.cloud/health"
            )

            assert result["status"] == "unknown"
            assert "requests module not available" in result["error"]

    def test_performance_metrics_limit(self, monitor):
        """Test that performance metrics are limited to last 100"""
        # Add 150 metrics
        for i in range(150):
            monitor.performance_metrics.append({"metric": i})

        report = monitor.generate_monitoring_report()

        # Should only have last 100
        assert len(report["performance_metrics"]) == 100
        # Should be the most recent ones
        assert report["performance_metrics"][0]["metric"] == 50
        assert report["performance_metrics"][-1]["metric"] == 149

    def test_polling_status_structure(self, monitor):
        """Test polling status has correct structure"""
        polling_status = monitor.check_polling_activity()

        assert "bitcoin_polling" in polling_status
        assert "kore_polling" in polling_status

        for status in polling_status.values():
            assert "status" in status
            assert "last_activity" in status
            assert "within_tolerance" in status

    @patch("bridge_relay_monitor.requests")
    def test_health_status_structure(self, mock_requests, monitor):
        """Test health status has correct structure"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_requests.get.return_value = mock_response

        monitor.monitor_services()

        for service, status in monitor.health_status.items():
            assert "status" in status
            assert "timestamp" in status
            assert status["status"] in ["healthy", "unhealthy", "unknown"]

    @patch("bridge_relay_monitor.requests")
    def test_response_time_measurement(self, mock_requests, monitor):
        """Test that response time is measured for healthy services"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_requests.get.return_value = mock_response

        result = monitor._check_service_health(
            "test_service", "http://api.korenet.cloud/health"
        )

        assert result["status"] == "healthy"
        assert "response_time_ms" in result
        assert isinstance(result["response_time_ms"], float)
        assert result["response_time_ms"] >= 0
