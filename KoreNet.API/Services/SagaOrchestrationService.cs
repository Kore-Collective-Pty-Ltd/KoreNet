using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using Prometheus;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface ISagaOrchestrationService
    {
        Task<SagaResult> ExecuteSagaAsync(string sagaId, List<SagaStep> steps);
        Task<bool> CompensateSagaAsync(string sagaId, List<SagaStep> executedSteps);
    }

    public class SagaStep
    {
        public string StepId { get; set; }
        public string StepName { get; set; }
        public Func<Task<bool>> Action { get; set; }
        public Func<Task<bool>> CompensatingAction { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class SagaResult
    {
        public string SagaId { get; set; }
        public bool Success { get; set; }
        public string Error { get; set; }
        public List<string> CompletedSteps { get; set; } = new();
        public List<string> FailedSteps { get; set; } = new();
    }

    public class SagaOrchestrationService : ISagaOrchestrationService
    {
        private static readonly Counter SagasExecuted = Metrics
            .CreateCounter("korenet_saga_executions_total",
                "Total saga executions",
                new CounterConfiguration { LabelNames = new[] { "status" } });

        private static readonly Counter SagaStepsExecuted = Metrics
            .CreateCounter("korenet_saga_steps_executed_total",
                "Total saga steps executed",
                new CounterConfiguration { LabelNames = new[] { "step_type" } });

        private static readonly Counter CompensationsTriggered = Metrics
            .CreateCounter("korenet_saga_compensations_triggered_total",
                "Total saga compensations triggered");

        private readonly ILogger<SagaOrchestrationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IEventSourcingService _eventSourcing;

        public SagaOrchestrationService(
            ILogger<SagaOrchestrationService> logger,
            IAuditTrail auditTrail,
            IEventSourcingService eventSourcing)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _eventSourcing = eventSourcing;
        }

        public async Task<SagaResult> ExecuteSagaAsync(string sagaId, List<SagaStep> steps)
        {
            var result = new SagaResult
            {
                SagaId = sagaId,
                Success = true
            };

            var executedSteps = new List<SagaStep>();

            _logger.LogInformation("Starting saga {SagaId} with {StepCount} steps", sagaId, steps.Count);

            await _eventSourcing.StoreEventAsync(sagaId, "SagaStarted", new
            {
                sagaId,
                stepCount = steps.Count,
                startedAt = DateTime.UtcNow
            });

            try
            {
                foreach (var step in steps)
                {
                    _logger.LogInformation("Executing saga step: {StepName}", step.StepName);

                    await _eventSourcing.StoreEventAsync(sagaId, "SagaStepStarted", new
                    {
                        sagaId,
                        stepId = step.StepId,
                        stepName = step.StepName
                    });

                    var stepSuccess = await step.Action();

                    if (stepSuccess)
                    {
                        executedSteps.Add(step);
                        result.CompletedSteps.Add(step.StepName);
                        SagaStepsExecuted.WithLabels("success").Inc();

                        await _eventSourcing.StoreEventAsync(sagaId, "SagaStepCompleted", new
                        {
                            sagaId,
                            stepId = step.StepId,
                            stepName = step.StepName
                        });
                    }
                    else
                    {
                        result.Success = false;
                        result.Error = $"Step {step.StepName} failed";
                        result.FailedSteps.Add(step.StepName);
                        SagaStepsExecuted.WithLabels("failure").Inc();

                        await _eventSourcing.StoreEventAsync(sagaId, "SagaStepFailed", new
                        {
                            sagaId,
                            stepId = step.StepId,
                            stepName = step.StepName,
                            error = "Step action returned false"
                        });

                        _logger.LogWarning("Saga step {StepName} failed, initiating compensation", step.StepName);

                        await CompensateSagaAsync(sagaId, executedSteps);

                        break;
                    }
                }

                if (result.Success)
                {
                    SagasExecuted.WithLabels("success").Inc();
                    await _eventSourcing.StoreEventAsync(sagaId, "SagaCompleted", new
                    {
                        sagaId,
                        completedAt = DateTime.UtcNow
                    });
                }
                else
                {
                    SagasExecuted.WithLabels("failure").Inc();
                    await _eventSourcing.StoreEventAsync(sagaId, "SagaFailed", new
                    {
                        sagaId,
                        error = result.Error,
                        failedAt = DateTime.UtcNow
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Saga {SagaId} failed with exception", sagaId);

                result.Success = false;
                result.Error = ex.Message;
                SagasExecuted.WithLabels("error").Inc();

                await CompensateSagaAsync(sagaId, executedSteps);

                await _eventSourcing.StoreEventAsync(sagaId, "SagaError", new
                {
                    sagaId,
                    error = ex.Message,
                    stackTrace = ex.StackTrace
                });
            }

            await _auditTrail.LogAsync("SagaExecuted", new
            {
                sagaId,
                success = result.Success,
                completedSteps = result.CompletedSteps,
                failedSteps = result.FailedSteps
            });

            return result;
        }

        public async Task<bool> CompensateSagaAsync(string sagaId, List<SagaStep> executedSteps)
        {
            _logger.LogWarning("Compensating saga {SagaId} with {StepCount} steps to roll back", sagaId, executedSteps.Count);

            CompensationsTriggered.Inc();

            await _eventSourcing.StoreEventAsync(sagaId, "SagaCompensationStarted", new
            {
                sagaId,
                stepCount = executedSteps.Count
            });

            var allCompensationsSucceeded = true;

            for (int i = executedSteps.Count - 1; i >= 0; i--)
            {
                var step = executedSteps[i];

                if (step.CompensatingAction != null)
                {
                    try
                    {
                        _logger.LogInformation("Executing compensation for step: {StepName}", step.StepName);

                        var compensationSuccess = await step.CompensatingAction();

                        if (compensationSuccess)
                        {
                            await _eventSourcing.StoreEventAsync(sagaId, "SagaStepCompensated", new
                            {
                                sagaId,
                                stepId = step.StepId,
                                stepName = step.StepName
                            });
                        }
                        else
                        {
                            _logger.LogError("Compensation failed for step: {StepName}", step.StepName);
                            allCompensationsSucceeded = false;

                            await _eventSourcing.StoreEventAsync(sagaId, "SagaStepCompensationFailed", new
                            {
                                sagaId,
                                stepId = step.StepId,
                                stepName = step.StepName
                            });
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "Exception during compensation for step: {StepName}", step.StepName);
                        allCompensationsSucceeded = false;

                        await _eventSourcing.StoreEventAsync(sagaId, "SagaStepCompensationError", new
                        {
                            sagaId,
                            stepId = step.StepId,
                            stepName = step.StepName,
                            error = ex.Message
                        });
                    }
                }
            }

            await _eventSourcing.StoreEventAsync(sagaId, "SagaCompensationCompleted", new
            {
                sagaId,
                success = allCompensationsSucceeded
            });

            return allCompensationsSucceeded;
        }
    }
}
