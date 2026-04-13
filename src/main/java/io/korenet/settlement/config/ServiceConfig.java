package io.korenet.settlement.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Value;

import io.korenet.settlement.service.BlockchainService;
import io.korenet.settlement.service.SettlementService;
import io.korenet.settlement.service.VaultService;
import io.korenet.settlement.service.QuorumService;
import io.korenet.settlement.service.QuantumSecurityService;
import io.korenet.settlement.client.PaymentServiceClient;
import io.korenet.settlement.client.ComplianceServiceClient;
import io.korenet.settlement.client.AuthServiceClient;
import io.korenet.settlement.repository.SettlementRepository;
import io.korenet.settlement.messaging.SettlementEventPublisher;

import io.korenet.cloudmon.security.CryptoProvider;
import io.korenet.cloudmon.metrics.MetricsService;

import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.LinkedBlockingQueue;

@Configuration
public class ServiceConfig {

    @Value("${settlement.processingThreads:10}")
    private int processingThreads;
    
    @Value("${settlement.maxQueueSize:1000}")
    private int maxQueueSize;
    
    @Value("${blockchain.network}")
    private String blockchainNetwork;
    
    @Value("${blockchain.confirmations}")
    private int blockchainConfirmations;
    
    @Value("${settlement.quantum.enabled:true}")
    private boolean quantumEnabled;

    @Bean
    public ExecutorService settlementExecutor() {
        return new ThreadPoolExecutor(
            processingThreads,
            processingThreads * 2,
            60L, TimeUnit.SECONDS,
            new LinkedBlockingQueue<>(maxQueueSize),
            new ThreadPoolExecutor.CallerRunsPolicy()
        );
    }
    
    @Bean
    public BlockchainService blockchainService(
            CryptoProvider cryptoProvider,
            MetricsService metricsService) {
        return new BlockchainService(
            blockchainNetwork,
            blockchainConfirmations,
            cryptoProvider,
            metricsService
        );
    }
    
    @Bean
    public SettlementService settlementService(
            SettlementRepository settlementRepository,
            BlockchainService blockchainService,
            VaultService vaultService,
            QuorumService quorumService,
            PaymentServiceClient paymentServiceClient,
            ComplianceServiceClient complianceServiceClient,
            SettlementEventPublisher eventPublisher,
            ExecutorService settlementExecutor,
            QuantumSecurityService quantumSecurityService,
            MetricsService metricsService) {
        
        return new SettlementService(
            settlementRepository,
            blockchainService,
            vaultService,
            quorumService,
            paymentServiceClient,
            complianceServiceClient,
            eventPublisher,
            settlementExecutor,
            quantumSecurityService,
            metricsService
        );
    }
    
    @Bean
    public QuantumSecurityService quantumSecurityService(
            @Value("${settlement.quantum.algorithm:SPHINCS+}") String algorithm,
            @Value("${settlement.quantum.keyRotationDays:30}") int keyRotationDays) {
        
        return new QuantumSecurityService(
            quantumEnabled,
            algorithm,
            keyRotationDays
        );
    }
}