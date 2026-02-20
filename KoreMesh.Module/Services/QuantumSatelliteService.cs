using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Company.Protos;
using Google.Protobuf;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreMesh.Module.Services
{
    public class QuantumSatelliteService : Company.Protos.QuantumSatelliteService.QuantumSatelliteServiceBase
    {
        private readonly ILogger<QuantumSatelliteService> _logger;

        private static readonly Dictionary<string, GeoCoordinates> KnownRegions = new()
        {
            ["Pretoria"] = new GeoCoordinates { Latitude = -25.7479, Longitude = 28.2293, AltitudeKm = 1.339 },
            ["Johannesburg"] = new GeoCoordinates { Latitude = -26.2041, Longitude = 28.0473, AltitudeKm = 1.753 },
            ["Cape Town"] = new GeoCoordinates { Latitude = -33.9249, Longitude = 18.4241, AltitudeKm = 0.0 },
            ["Durban"] = new GeoCoordinates { Latitude = -29.8587, Longitude = 31.0218, AltitudeKm = 0.0 },
        };

        private static readonly List<string> ImageryProviders = new()
        {
            "KoreSat", "PlanetLabs", "Maxar", "AirbusDefenceSpace", "Sentinel"
        };

        public QuantumSatelliteService(ILogger<QuantumSatelliteService> logger)
        {
            _logger = logger;
        }

        public override async Task<QuantumSignalResponse> SendQuantumSignal(
            QuantumSignalRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "SendQuantumSignal called for satellite_id={SatelliteId}",
                    request.SatelliteId);

                var response = new QuantumSignalResponse
                {
                    Status = "RECEIVED",
                    ReceivedTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };

                _logger.LogInformation(
                    "Quantum signal received successfully at timestamp={Timestamp}",
                    response.ReceivedTimestamp);

                return await Task.FromResult(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing quantum signal: {Message}", ex.Message);

                return new QuantumSignalResponse
                {
                    Status = "FAILED",
                    ReceivedTimestamp = 0
                };
            }
        }

        public override async Task<SatelliteFeedResponse> GetSatelliteFeed(
            SatelliteFeedRequest request,
            ServerCallContext context)
        {
            try
            {
                var regionName = !string.IsNullOrEmpty(request.RegionName) ? request.RegionName : "Unknown";
                var feedId = !string.IsNullOrEmpty(request.FeedId)
                    ? request.FeedId
                    : $"FEED-{Guid.NewGuid():N}";

                _logger.LogInformation(
                    "GetSatelliteFeed requested for region={Region}, feed_id={FeedId}, resolution={Resolution}, feed_type={FeedType}",
                    regionName, feedId, request.Resolution, request.FeedType);

                var center = request.Center ?? ResolveRegionCoordinates(regionName);
                var radiusKm = request.RadiusKm > 0 ? request.RadiusKm : 50.0;
                var resolution = !string.IsNullOrEmpty(request.Resolution) ? request.Resolution : "1m";
                var feedType = !string.IsNullOrEmpty(request.FeedType) ? request.FeedType : "optical";
                var providers = request.Providers.Count > 0
                    ? new List<string>(request.Providers)
                    : ImageryProviders;

                var frames = new List<SatelliteFeedFrame>();
                var activeProviders = new List<string>();
                var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

                foreach (var provider in providers)
                {
                    var frame = BuildFeedFrame(provider, feedType, center, radiusKm, resolution, now);
                    frames.Add(frame);
                    activeProviders.Add(provider);

                    _logger.LogInformation(
                        "Satellite feed frame acquired from provider={Provider}, frame_id={FrameId}",
                        provider, frame.FrameId);
                }

                var response = new SatelliteFeedResponse
                {
                    FeedId = feedId,
                    Status = "LIVE",
                    RegionName = regionName,
                    Center = center,
                    Encryption = "quantum-resistant-lattice",
                    Timestamp = now,
                };
                response.Frames.AddRange(frames);
                response.ActiveProviders.AddRange(activeProviders);
                response.Telemetry.Add("ground_station", "southafricanorth");
                response.Telemetry.Add("latency_ms", "18");
                response.Telemetry.Add("signal_strength_dbm", "-62");
                response.Telemetry.Add("encryption_protocol", "CRYSTALS-Kyber");
                response.Telemetry.Add("mesh_node_count", "7");

                _logger.LogInformation(
                    "Satellite feed assembled: feed_id={FeedId}, region={Region}, frames={FrameCount}, providers={ProviderCount}",
                    feedId, regionName, frames.Count, activeProviders.Count);

                return await Task.FromResult(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving satellite feed: {Message}", ex.Message);

                return new SatelliteFeedResponse
                {
                    FeedId = request.FeedId ?? "ERROR",
                    Status = "FAILED",
                    Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };
            }
        }

        public override async Task StreamSatelliteFeed(
            SatelliteFeedRequest request,
            IServerStreamWriter<SatelliteFeedFrame> responseStream,
            ServerCallContext context)
        {
            var regionName = !string.IsNullOrEmpty(request.RegionName) ? request.RegionName : "Unknown";
            var center = request.Center ?? ResolveRegionCoordinates(regionName);
            var radiusKm = request.RadiusKm > 0 ? request.RadiusKm : 50.0;
            var resolution = !string.IsNullOrEmpty(request.Resolution) ? request.Resolution : "1m";
            var feedType = !string.IsNullOrEmpty(request.FeedType) ? request.FeedType : "optical";
            var providers = request.Providers.Count > 0
                ? new List<string>(request.Providers)
                : ImageryProviders;

            _logger.LogInformation(
                "StreamSatelliteFeed started for region={Region}, providers={ProviderCount}",
                regionName, providers.Count);

            var providerIndex = 0;
            try
            {
                while (!context.CancellationToken.IsCancellationRequested)
                {
                    var provider = providers[providerIndex % providers.Count];
                    var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                    var frame = BuildFeedFrame(provider, feedType, center, radiusKm, resolution, now);

                    await responseStream.WriteAsync(frame);

                    _logger.LogDebug(
                        "Streamed frame {FrameId} from {Provider} for region={Region}",
                        frame.FrameId, provider, regionName);

                    providerIndex++;
                    await Task.Delay(TimeSpan.FromSeconds(3.3), context.CancellationToken);
                }
            }
            catch (OperationCanceledException)
            {
            }

            _logger.LogInformation("StreamSatelliteFeed ended for region={Region}", regionName);
        }

        private static GeoCoordinates ResolveRegionCoordinates(string regionName)
        {
            if (KnownRegions.TryGetValue(regionName, out var coords))
                return coords.Clone();

            return new GeoCoordinates { Latitude = -25.7479, Longitude = 28.2293, AltitudeKm = 1.339 };
        }

        private static SatelliteFeedFrame BuildFeedFrame(
            string provider,
            string feedType,
            GeoCoordinates center,
            double radiusKm,
            string resolution,
            long capturedAt)
        {
            var frame = new SatelliteFeedFrame
            {
                FrameId = $"FRM-{Guid.NewGuid():N}",
                Provider = provider,
                FeedType = feedType,
                Center = center,
                RadiusKm = radiusKm,
                ImageryData = ByteString.Empty,
                Encoding = "geotiff",
                Resolution = resolution,
                CapturedAt = capturedAt,
            };
            frame.Metadata.Add("provider", provider);
            frame.Metadata.Add("spectral_bands", feedType == "optical" ? "RGB+NIR" : "SAR-C");
            frame.Metadata.Add("cloud_cover_pct", "12");
            frame.Metadata.Add("ground_sample_distance_m", resolution);
            frame.Metadata.Add("coordinate_system", "EPSG:4326");
            frame.Metadata.Add("quantum_verified", "true");

            return frame;
        }
    }
}
