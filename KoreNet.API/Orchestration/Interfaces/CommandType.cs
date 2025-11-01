using System;

namespace KoreNet.API.Orchestration.Interfaces
{
    /// <summary>
    /// Strongly-typed command types for orchestration routing.
    /// Military security: Only commands in this enum are allowed.
    /// </summary>
    public enum CommandType
    {
        // AI Commands
        BenjiiProcess,
        BenjiiAnalyze,
        SentinelRoute,
        SentinelAnalyst,
        SentinelStrategist,
        SentinelExecutor,
        NvidiaFoundryInference,
        NvidiaFoundryTrain,
        
        // ML Commands
        MLTrain,
        MLPredict,
        MLIntegrateSystemData,
        
        // Blockchain Commands
        BlockchainCreateEscrow,
        BlockchainReleaseEscrow,
        BlockchainExecuteContract,
        BlockchainUniversalOperation,
        
        // LICK Commands
        LickSign,
        LickVerify,
        LickUniversalSign,
        LickUniversalVerify,
        
        // Kore Services Commands
        KoreRouterRoute,
        TreasuryTransfer,
        TreasuryReserve,
        GovernanceProposal,
        ComplianceCheck,
        KoreNowExecute,
        KoreIdVerify,
        KorePulseMonitor,
        KoreHQCommand,
        QuestExecute,
        ITTTransfer,
        KIPProcess,
        SaharaRoute,
        RRRExecute,
        SymbolicProcess,
        PassportVerify,
        SatelliteSync,
        
        KoreNationGovernance,
        KoreNationPolicy,
        KoreSocietyManage,
        KoreSocietyCommunity,
        KoreChainSync,
        KoreChainValidate
    }
    
    public static class CommandTypeExtensions
    {
        public static bool IsValid(this string commandTypeString)
        {
            return Enum.TryParse<CommandType>(commandTypeString, true, out _);
        }
        
        public static CommandType Parse(this string commandTypeString)
        {
            if (!Enum.TryParse<CommandType>(commandTypeString, true, out var result))
            {
                throw new ArgumentException($"Invalid command type: {commandTypeString}. Must be one of: {string.Join(", ", Enum.GetNames(typeof(CommandType)))}");
            }
            return result;
        }
    }
}
