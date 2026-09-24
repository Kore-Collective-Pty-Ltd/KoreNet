using Common.Fabric.Services;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Scan previously fabricated a permanent "0 anomalies, riskScore 0.01, VERIFIED"
/// verdict regardless of input; these tests exist so the verdict always comes from
/// a real anomaly-detection call.
/// </summary>
public sealed class SniffSniffControllerScanTests
{
    [Fact]
    public async Task Scan_MissingSubject_ReturnsBadRequestWithoutCallingDetection()
    {
        var anomalyDetection = new Mock<IAnomalyDetectionService>(MockBehavior.Strict);
        var controller = BuildController(anomalyDetection.Object);

        var result = await controller.Scan(new SniffScanRequest());

        Assert.IsType<BadRequestObjectResult>(result);
        anomalyDetection.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task Scan_DelegatesToAnomalyDetection_AndReturnsRealVerdict()
    {
        var detectionResult = new AnomalyDetectionResult
        {
            IsAnomaly = true,
            AnomalyScore = 0.91,
            AnomalyType = "STATISTICAL_OUTLIER",
            Confidence = 0.85,
            Recommendation = "IMMEDIATE_REVIEW",
        };
        AnomalyDetectionRequest? captured = null;
        var anomalyDetection = new Mock<IAnomalyDetectionService>();
        anomalyDetection
            .Setup(s => s.DetectAnomaliesAsync(It.IsAny<AnomalyDetectionRequest>(), It.IsAny<CancellationToken>()))
            .Callback<AnomalyDetectionRequest, CancellationToken>((request, _) => captured = request)
            .ReturnsAsync(detectionResult);
        var controller = BuildController(anomalyDetection.Object);

        var result = await controller.Scan(new SniffScanRequest { TransactionId = "TXN-1" });

        var ok = Assert.IsType<OkObjectResult>(result);
        Assert.NotNull(captured);
        Assert.Equal("TXN-1", captured!.KoreId);
        var payload = ok.Value!;
        var anomalous = payload.GetType().GetProperty("anomalous")!.GetValue(payload);
        Assert.Equal(true, anomalous);
        var score = payload.GetType().GetProperty("anomalyScore")!.GetValue(payload);
        Assert.Equal(0.91, score);
    }

    private static SniffSniffController BuildController(IAnomalyDetectionService anomalyDetection) =>
        new(
            NullLogger<SniffSniffController>.Instance,
            Mock.Of<IUniversalLickService>(),
            Mock.Of<IUniversalVisibilityService>(),
            anomalyDetection);
}
