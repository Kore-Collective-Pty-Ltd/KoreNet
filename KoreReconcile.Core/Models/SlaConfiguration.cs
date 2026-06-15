namespace KoreReconcile.Core.Models
{
    /// <summary>
    /// SLA configuration for reconciliation timeouts by corridor/bank.
    /// Configurable defaults with corridor-specific overrides.
    /// </summary>
    public class SlaConfiguration
    {
        public string CorridorCode { get; set; } = "DEFAULT";
        public string? BankCode { get; set; }
        public string? Currency { get; set; }
        
        /// <summary>
        /// Time allowed from ACK to Debit confirmation (default: 2 hours)
        /// </summary>
        public TimeSpan AckToDebitTimeout { get; set; } = TimeSpan.FromHours(2);
        
        /// <summary>
        /// Time allowed from Debit to Inbound visibility (default: 6 hours)
        /// </summary>
        public TimeSpan DebitToInboundTimeout { get; set; } = TimeSpan.FromHours(6);
        
        /// <summary>
        /// Time allowed from Inbound to Credit posting (default: 2 hours)
        /// </summary>
        public TimeSpan InboundToCreditTimeout { get; set; } = TimeSpan.FromHours(2);
        
        /// <summary>
        /// Maximum total time for end-to-end settlement (default: 24 hours)
        /// </summary>
        public TimeSpan TotalMaxTimeout { get; set; } = TimeSpan.FromHours(24);
        
        /// <summary>
        /// Time before high-severity escalation is triggered (default: 24 hours)
        /// </summary>
        public TimeSpan HighSeverityEscalationTimeout { get; set; } = TimeSpan.FromHours(24);
        
        /// <summary>
        /// Polling interval for active transactions (default: 5 minutes)
        /// </summary>
        public TimeSpan PollingInterval { get; set; } = TimeSpan.FromMinutes(5);
        
        /// <summary>
        /// Whether this corridor is enabled for reconciliation
        /// </summary>
        public bool IsEnabled { get; set; } = true;
        
        /// <summary>
        /// Priority level for this corridor (higher = more important)
        /// </summary>
        public int Priority { get; set; } = 1;
        
        /// <summary>
        /// Business hours start (UTC) for SLA calculation
        /// </summary>
        public TimeOnly? BusinessHoursStart { get; set; }
        
        /// <summary>
        /// Business hours end (UTC) for SLA calculation
        /// </summary>
        public TimeOnly? BusinessHoursEnd { get; set; }
        
        /// <summary>
        /// Whether to exclude weekends from SLA calculation
        /// </summary>
        public bool ExcludeWeekends { get; set; } = false;
        
        /// <summary>
        /// Holiday dates to exclude from SLA calculation
        /// </summary>
        public List<DateOnly> HolidayDates { get; set; } = new();

        public static SlaConfiguration Default => new()
        {
            CorridorCode = "DEFAULT",
            AckToDebitTimeout = TimeSpan.FromHours(2),
            DebitToInboundTimeout = TimeSpan.FromHours(6),
            InboundToCreditTimeout = TimeSpan.FromHours(2),
            TotalMaxTimeout = TimeSpan.FromHours(24),
            HighSeverityEscalationTimeout = TimeSpan.FromHours(24),
            PollingInterval = TimeSpan.FromMinutes(5),
            IsEnabled = true,
            Priority = 1
        };

        public static SlaConfiguration ForAbnAmro => new()
        {
            CorridorCode = "ABN_AMRO",
            BankCode = "ABNANL2A",
            AckToDebitTimeout = TimeSpan.FromHours(2),
            DebitToInboundTimeout = TimeSpan.FromHours(4),
            InboundToCreditTimeout = TimeSpan.FromHours(2),
            TotalMaxTimeout = TimeSpan.FromHours(18),
            HighSeverityEscalationTimeout = TimeSpan.FromHours(18),
            PollingInterval = TimeSpan.FromMinutes(3),
            IsEnabled = true,
            Priority = 2,
            BusinessHoursStart = new TimeOnly(7, 0),
            BusinessHoursEnd = new TimeOnly(18, 0),
            ExcludeWeekends = true
        };

        public static SlaConfiguration ForRabobank => new()
        {
            CorridorCode = "RABOBANK",
            BankCode = "RABONL2U",
            AckToDebitTimeout = TimeSpan.FromHours(2),
            DebitToInboundTimeout = TimeSpan.FromHours(4),
            InboundToCreditTimeout = TimeSpan.FromHours(2),
            TotalMaxTimeout = TimeSpan.FromHours(18),
            HighSeverityEscalationTimeout = TimeSpan.FromHours(18),
            PollingInterval = TimeSpan.FromMinutes(3),
            IsEnabled = true,
            Priority = 2,
            BusinessHoursStart = new TimeOnly(7, 0),
            BusinessHoursEnd = new TimeOnly(18, 0),
            ExcludeWeekends = true
        };

        public static SlaConfiguration ForMalta => new()
        {
            CorridorCode = "MALTA",
            BankCode = "VALLMTMT",
            AckToDebitTimeout = TimeSpan.FromHours(3),
            DebitToInboundTimeout = TimeSpan.FromHours(8),
            InboundToCreditTimeout = TimeSpan.FromHours(3),
            TotalMaxTimeout = TimeSpan.FromHours(36),
            HighSeverityEscalationTimeout = TimeSpan.FromHours(36),
            PollingInterval = TimeSpan.FromMinutes(10),
            IsEnabled = true,
            Priority = 1,
            BusinessHoursStart = new TimeOnly(8, 0),
            BusinessHoursEnd = new TimeOnly(17, 0),
            ExcludeWeekends = true
        };

        public static SlaConfiguration ForSouthAfrica => new()
        {
            CorridorCode = "SOUTH_AFRICA",
            Currency = "ZAR",
            AckToDebitTimeout = TimeSpan.FromHours(1),
            DebitToInboundTimeout = TimeSpan.FromHours(2),
            InboundToCreditTimeout = TimeSpan.FromHours(1),
            TotalMaxTimeout = TimeSpan.FromHours(8),
            HighSeverityEscalationTimeout = TimeSpan.FromHours(8),
            PollingInterval = TimeSpan.FromMinutes(2),
            IsEnabled = true,
            Priority = 3,
            BusinessHoursStart = new TimeOnly(6, 0),
            BusinessHoursEnd = new TimeOnly(18, 0),
            ExcludeWeekends = true
        };

        public static SlaConfiguration ForUAE => new()
        {
            CorridorCode = "UAE",
            Currency = "AED",
            AckToDebitTimeout = TimeSpan.FromHours(2),
            DebitToInboundTimeout = TimeSpan.FromHours(4),
            InboundToCreditTimeout = TimeSpan.FromHours(2),
            TotalMaxTimeout = TimeSpan.FromHours(12),
            HighSeverityEscalationTimeout = TimeSpan.FromHours(12),
            PollingInterval = TimeSpan.FromMinutes(3),
            IsEnabled = true,
            Priority = 2,
            BusinessHoursStart = new TimeOnly(5, 0),
            BusinessHoursEnd = new TimeOnly(14, 0),
            ExcludeWeekends = false
        };
    }

    /// <summary>
    /// SLA deadline calculator for transaction monitoring.
    /// </summary>
    public class SlaDeadlineCalculator
    {
        public SlaDeadlines CalculateDeadlines(DateTime transactionCreatedAt, SlaConfiguration config)
        {
            var deadlines = new SlaDeadlines
            {
                TransactionCreatedAt = transactionCreatedAt,
                CorridorCode = config.CorridorCode,
                CalculatedAt = DateTime.UtcNow
            };

            if (config.ExcludeWeekends || config.BusinessHoursStart.HasValue)
            {
                deadlines.AckToDebitDeadline = CalculateBusinessHoursDeadline(
                    transactionCreatedAt, config.AckToDebitTimeout, config);
                deadlines.DebitToInboundDeadline = CalculateBusinessHoursDeadline(
                    deadlines.AckToDebitDeadline, config.DebitToInboundTimeout, config);
                deadlines.InboundToCreditDeadline = CalculateBusinessHoursDeadline(
                    deadlines.DebitToInboundDeadline, config.InboundToCreditTimeout, config);
                deadlines.TotalMaxDeadline = CalculateBusinessHoursDeadline(
                    transactionCreatedAt, config.TotalMaxTimeout, config);
                deadlines.HighSeverityEscalationDeadline = CalculateBusinessHoursDeadline(
                    transactionCreatedAt, config.HighSeverityEscalationTimeout, config);
            }
            else
            {
                deadlines.AckToDebitDeadline = transactionCreatedAt.Add(config.AckToDebitTimeout);
                deadlines.DebitToInboundDeadline = deadlines.AckToDebitDeadline.Add(config.DebitToInboundTimeout);
                deadlines.InboundToCreditDeadline = deadlines.DebitToInboundDeadline.Add(config.InboundToCreditTimeout);
                deadlines.TotalMaxDeadline = transactionCreatedAt.Add(config.TotalMaxTimeout);
                deadlines.HighSeverityEscalationDeadline = transactionCreatedAt.Add(config.HighSeverityEscalationTimeout);
            }

            return deadlines;
        }

        public SlaBreachResult CheckForBreach(DateTime currentTime, SlaDeadlines deadlines, string currentState)
        {
            var result = new SlaBreachResult
            {
                CheckedAt = currentTime,
                CurrentState = currentState
            };

            if (currentTime > deadlines.TotalMaxDeadline)
            {
                result.IsBreached = true;
                result.BreachType = SlaBreachType.TotalMax;
                result.BreachedDeadline = deadlines.TotalMaxDeadline;
                result.BreachDuration = currentTime - deadlines.TotalMaxDeadline;
                return result;
            }

            if (currentTime > deadlines.HighSeverityEscalationDeadline)
            {
                result.IsBreached = true;
                result.BreachType = SlaBreachType.HighSeverityEscalation;
                result.BreachedDeadline = deadlines.HighSeverityEscalationDeadline;
                result.BreachDuration = currentTime - deadlines.HighSeverityEscalationDeadline;
                return result;
            }

            switch (currentState)
            {
                case "NEW":
                case "ACK_RECEIVED":
                    if (currentTime > deadlines.AckToDebitDeadline)
                    {
                        result.IsBreached = true;
                        result.BreachType = SlaBreachType.AckToDebit;
                        result.BreachedDeadline = deadlines.AckToDebitDeadline;
                        result.BreachDuration = currentTime - deadlines.AckToDebitDeadline;
                    }
                    break;

                case "DEBIT_CONFIRMED":
                case "CORRESPONDENT_IN_FLIGHT":
                    if (currentTime > deadlines.DebitToInboundDeadline)
                    {
                        result.IsBreached = true;
                        result.BreachType = SlaBreachType.DebitToInbound;
                        result.BreachedDeadline = deadlines.DebitToInboundDeadline;
                        result.BreachDuration = currentTime - deadlines.DebitToInboundDeadline;
                    }
                    break;

                case "BENEFICIARY_INBOUND_VISIBLE":
                    if (currentTime > deadlines.InboundToCreditDeadline)
                    {
                        result.IsBreached = true;
                        result.BreachType = SlaBreachType.InboundToCredit;
                        result.BreachedDeadline = deadlines.InboundToCreditDeadline;
                        result.BreachDuration = currentTime - deadlines.InboundToCreditDeadline;
                    }
                    break;
            }

            return result;
        }

        private DateTime CalculateBusinessHoursDeadline(DateTime startTime, TimeSpan duration, SlaConfiguration config)
        {
            var currentTime = startTime;
            var remainingDuration = duration;

            while (remainingDuration > TimeSpan.Zero)
            {
                if (IsBusinessDay(currentTime, config))
                {
                    var businessStart = config.BusinessHoursStart ?? new TimeOnly(0, 0);
                    var businessEnd = config.BusinessHoursEnd ?? new TimeOnly(23, 59, 59);

                    var currentTimeOnly = TimeOnly.FromDateTime(currentTime);
                    
                    if (currentTimeOnly >= businessStart && currentTimeOnly < businessEnd)
                    {
                        var availableToday = businessEnd.ToTimeSpan() - currentTimeOnly.ToTimeSpan();
                        
                        if (availableToday >= remainingDuration)
                        {
                            return currentTime.Add(remainingDuration);
                        }
                        else
                        {
                            remainingDuration -= availableToday;
                            currentTime = currentTime.Date.AddDays(1).Add(businessStart.ToTimeSpan());
                        }
                    }
                    else if (currentTimeOnly < businessStart)
                    {
                        currentTime = currentTime.Date.Add(businessStart.ToTimeSpan());
                    }
                    else
                    {
                        currentTime = currentTime.Date.AddDays(1).Add(businessStart.ToTimeSpan());
                    }
                }
                else
                {
                    currentTime = currentTime.Date.AddDays(1).Add(
                        (config.BusinessHoursStart ?? new TimeOnly(0, 0)).ToTimeSpan());
                }
            }

            return currentTime;
        }

        private bool IsBusinessDay(DateTime dateTime, SlaConfiguration config)
        {
            if (config.ExcludeWeekends && 
                (dateTime.DayOfWeek == DayOfWeek.Saturday || dateTime.DayOfWeek == DayOfWeek.Sunday))
            {
                return false;
            }

            if (config.HolidayDates.Contains(DateOnly.FromDateTime(dateTime)))
            {
                return false;
            }

            return true;
        }
    }

    public class SlaDeadlines
    {
        public DateTime TransactionCreatedAt { get; set; }
        public string CorridorCode { get; set; } = string.Empty;
        public DateTime AckToDebitDeadline { get; set; }
        public DateTime DebitToInboundDeadline { get; set; }
        public DateTime InboundToCreditDeadline { get; set; }
        public DateTime TotalMaxDeadline { get; set; }
        public DateTime HighSeverityEscalationDeadline { get; set; }
        public DateTime CalculatedAt { get; set; }
    }

    public class SlaBreachResult
    {
        public DateTime CheckedAt { get; set; }
        public string CurrentState { get; set; } = string.Empty;
        public bool IsBreached { get; set; }
        public SlaBreachType BreachType { get; set; }
        public DateTime BreachedDeadline { get; set; }
        public TimeSpan BreachDuration { get; set; }
    }

    public enum SlaBreachType
    {
        None,
        AckToDebit,
        DebitToInbound,
        InboundToCredit,
        TotalMax,
        HighSeverityEscalation
    }
}
