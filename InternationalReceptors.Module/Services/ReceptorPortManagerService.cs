using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using InternationalReceptors.Module.Config;
using InternationalReceptors.Module.Models;
using Microsoft.Extensions.Logging;

namespace InternationalReceptors.Module.Services;

public interface IReceptorPortManagerService
{
    Task<ReceptorStatusResponse> GetStatusAsync();
    List<ReceptorPortConfig> GetActivePorts();
    List<ReceptorPortConfig> GetInboundPorts();
    List<ReceptorPortConfig> GetOutboundPorts();
    bool IsPortEnabled(string portId);
}

public class ReceptorPortManagerService : IReceptorPortManagerService
{
    private readonly ILogger<ReceptorPortManagerService> _logger;
    private readonly InternationalReceptorsConfig _config;
    private readonly List<ReceptorPortConfig> _ports;

    public ReceptorPortManagerService(
        ILogger<ReceptorPortManagerService> logger,
        InternationalReceptorsConfig config)
    {
        _logger = logger;
        _config = config;
        _ports = BuildPortRegistry();
    }

    public Task<ReceptorStatusResponse> GetStatusAsync()
    {
        var activePorts = _ports.Where(p => p.Enabled).ToList();

        var response = new ReceptorStatusResponse
        {
            ServiceName = "international-receptors",
            Version = "77777.7.7",
            Status = "healthy",
            ActiveInboundPorts = activePorts.Count(p => p.Direction == ReceptorDirection.INBOUND),
            ActiveOutboundPorts = activePorts.Count(p => p.Direction == ReceptorDirection.OUTBOUND),
            Ports = activePorts,
            Metrics = new Dictionary<string, object>
            {
                { "totalPorts", _ports.Count },
                { "enabledPorts", activePorts.Count },
                { "inboundEnabled", _config.Inbound.Enabled },
                { "outboundEnabled", _config.Outbound.Enabled },
                { "debitDeliveryEnabled", _config.DebitDelivery.Enabled },
                { "complianceGateActive", true },
                { "activeRails", _config.Inbound.ActiveRails.Count + _config.Outbound.ActiveRails.Count }
            },
            Timestamp = DateTime.UtcNow
        };

        return Task.FromResult(response);
    }

    public List<ReceptorPortConfig> GetActivePorts()
    {
        return _ports.Where(p => p.Enabled).ToList();
    }

    public List<ReceptorPortConfig> GetInboundPorts()
    {
        return _ports.Where(p => p.Direction == ReceptorDirection.INBOUND && p.Enabled).ToList();
    }

    public List<ReceptorPortConfig> GetOutboundPorts()
    {
        return _ports.Where(p => p.Direction == ReceptorDirection.OUTBOUND && p.Enabled).ToList();
    }

    public bool IsPortEnabled(string portId)
    {
        return _ports.Any(p => p.PortId == portId && p.Enabled);
    }

    private List<ReceptorPortConfig> BuildPortRegistry()
    {
        var ports = new List<ReceptorPortConfig>();
        var supportedCurrencies = new List<string> { "USD", "EUR", "GBP", "ZAR", "AED", "CHF", "JPY", "AUD", "CAD", "SGD", "BTC", "ETH", "USDT", "USDC", "BNB", "SOL" };

        if (_config.Ports.SwiftListenerEnabled)
        {
            ports.Add(new ReceptorPortConfig
            {
                PortId = "SWIFT_INBOUND",
                Name = "SWIFT MT103/MT202 Inbound Receptor",
                Direction = ReceptorDirection.INBOUND,
                Rail = ReceptorRail.SWIFT,
                Enabled = _config.Inbound.Enabled && _config.Inbound.ActiveRails.Contains("SWIFT"),
                Endpoint = "0.0.0.0",
                Port = _config.Ports.SwiftListenerPort,
                Protocol = "HTTPS",
                SupportedCurrencies = supportedCurrencies
            });
            ports.Add(new ReceptorPortConfig
            {
                PortId = "SWIFT_OUTBOUND",
                Name = "SWIFT MT103 Outbound Dispatch",
                Direction = ReceptorDirection.OUTBOUND,
                Rail = ReceptorRail.SWIFT,
                Enabled = _config.Outbound.Enabled && _config.Outbound.ActiveRails.Contains("SWIFT"),
                Endpoint = "0.0.0.0",
                Port = _config.Ports.SwiftListenerPort,
                Protocol = "HTTPS",
                SupportedCurrencies = supportedCurrencies
            });
        }

        if (_config.Ports.SepaListenerEnabled)
        {
            ports.Add(new ReceptorPortConfig
            {
                PortId = "SEPA_INBOUND",
                Name = "SEPA PACS.008 Inbound Receptor",
                Direction = ReceptorDirection.INBOUND,
                Rail = ReceptorRail.SEPA,
                Enabled = _config.Inbound.Enabled && _config.Inbound.ActiveRails.Contains("SEPA"),
                Endpoint = "0.0.0.0",
                Port = _config.Ports.SepaListenerPort,
                Protocol = "HTTPS",
                SupportedCurrencies = new List<string> { "EUR" }
            });
            ports.Add(new ReceptorPortConfig
            {
                PortId = "SEPA_OUTBOUND",
                Name = "SEPA PACS.008 Outbound Dispatch",
                Direction = ReceptorDirection.OUTBOUND,
                Rail = ReceptorRail.SEPA,
                Enabled = _config.Outbound.Enabled && _config.Outbound.ActiveRails.Contains("SEPA"),
                Endpoint = "0.0.0.0",
                Port = _config.Ports.SepaListenerPort,
                Protocol = "HTTPS",
                SupportedCurrencies = new List<string> { "EUR" }
            });
        }

        if (_config.Ports.FedwireListenerEnabled)
        {
            ports.Add(new ReceptorPortConfig
            {
                PortId = "FEDWIRE_INBOUND",
                Name = "Fedwire IMAD/OMAD Inbound Receptor",
                Direction = ReceptorDirection.INBOUND,
                Rail = ReceptorRail.Fedwire,
                Enabled = _config.Inbound.Enabled && _config.Inbound.ActiveRails.Contains("Fedwire"),
                Endpoint = "0.0.0.0",
                Port = _config.Ports.FedwireListenerPort,
                Protocol = "HTTPS",
                SupportedCurrencies = new List<string> { "USD" }
            });
            ports.Add(new ReceptorPortConfig
            {
                PortId = "FEDWIRE_OUTBOUND",
                Name = "Fedwire Outbound Dispatch",
                Direction = ReceptorDirection.OUTBOUND,
                Rail = ReceptorRail.Fedwire,
                Enabled = _config.Outbound.Enabled && _config.Outbound.ActiveRails.Contains("Fedwire"),
                Endpoint = "0.0.0.0",
                Port = _config.Ports.FedwireListenerPort,
                Protocol = "HTTPS",
                SupportedCurrencies = new List<string> { "USD" }
            });
        }

        if (_config.Ports.Target2ListenerEnabled)
        {
            ports.Add(new ReceptorPortConfig
            {
                PortId = "TARGET2_INBOUND",
                Name = "TARGET2 Settlement Inbound Receptor",
                Direction = ReceptorDirection.INBOUND,
                Rail = ReceptorRail.TARGET2,
                Enabled = _config.Inbound.Enabled && _config.Inbound.ActiveRails.Contains("TARGET2"),
                Endpoint = "0.0.0.0",
                Port = _config.Ports.Target2ListenerPort,
                Protocol = "HTTPS",
                SupportedCurrencies = new List<string> { "EUR" }
            });
            ports.Add(new ReceptorPortConfig
            {
                PortId = "TARGET2_OUTBOUND",
                Name = "TARGET2 Settlement Outbound Dispatch",
                Direction = ReceptorDirection.OUTBOUND,
                Rail = ReceptorRail.TARGET2,
                Enabled = _config.Outbound.Enabled && _config.Outbound.ActiveRails.Contains("TARGET2"),
                Endpoint = "0.0.0.0",
                Port = _config.Ports.Target2ListenerPort,
                Protocol = "HTTPS",
                SupportedCurrencies = new List<string> { "EUR" }
            });
        }

        if (_config.Ports.BlockchainListenerEnabled)
        {
            ports.Add(new ReceptorPortConfig
            {
                PortId = "BLOCKCHAIN_INBOUND",
                Name = "Blockchain Confirmation Inbound Receptor",
                Direction = ReceptorDirection.INBOUND,
                Rail = ReceptorRail.Blockchain,
                Enabled = _config.Inbound.Enabled && _config.Inbound.ActiveRails.Contains("Blockchain"),
                Endpoint = "0.0.0.0",
                Port = _config.Ports.BlockchainListenerPort,
                Protocol = "HTTPS",
                SupportedCurrencies = new List<string> { "BTC", "ETH", "USDT", "USDC", "BNB", "SOL" }
            });
            ports.Add(new ReceptorPortConfig
            {
                PortId = "BLOCKCHAIN_OUTBOUND",
                Name = "Blockchain Outbound Dispatch",
                Direction = ReceptorDirection.OUTBOUND,
                Rail = ReceptorRail.Blockchain,
                Enabled = _config.Outbound.Enabled && _config.Outbound.ActiveRails.Contains("Blockchain"),
                Endpoint = "0.0.0.0",
                Port = _config.Ports.BlockchainListenerPort,
                Protocol = "HTTPS",
                SupportedCurrencies = new List<string> { "BTC", "ETH", "USDT", "USDC", "BNB", "SOL" }
            });
        }

        if (_config.Ports.WebhookReceiverEnabled)
        {
            ports.Add(new ReceptorPortConfig
            {
                PortId = "WEBHOOK_INBOUND",
                Name = "Webhook Receiver Inbound",
                Direction = ReceptorDirection.INBOUND,
                Rail = ReceptorRail.SWIFT,
                Enabled = _config.Inbound.Enabled,
                Endpoint = "0.0.0.0",
                Port = _config.Ports.WebhookReceiverPort,
                Protocol = "HTTPS",
                SupportedCurrencies = supportedCurrencies
            });
        }

        _logger.LogInformation(
            "International receptor port registry built: Total={Total}, Enabled={Enabled}, Inbound={Inbound}, Outbound={Outbound}",
            ports.Count,
            ports.Count(p => p.Enabled),
            ports.Count(p => p.Direction == ReceptorDirection.INBOUND && p.Enabled),
            ports.Count(p => p.Direction == ReceptorDirection.OUTBOUND && p.Enabled));

        return ports;
    }
}
