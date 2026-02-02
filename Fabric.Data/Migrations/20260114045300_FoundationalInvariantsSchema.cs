using System;
using Microsoft.EntityFrameworkCore.Migrations;
using System.Security.Cryptography;

#nullable disable

namespace Fabric.Data.Migrations
{
    /// <summary>
    /// Migration for Foundational Invariants Layer (FIL) entities.
    /// Version 7.7.7 - KoreNet Totality Execution Phase 4 Seal
    /// 
    /// Creates the 'invariants' schema with tables:
    /// - foundational_invariants: Core axiom definitions
    /// - invariant_violations: Violation audit trail
    /// - axiomatic_state_machines: State machine tracking
    /// - acknowledgement_events: ACK events that cannot be suppressed
    /// - convergence_obligations: Convergence tracking
    /// </summary>
    public partial class FoundationalInvariantsSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Create the invariants schema
            migrationBuilder.EnsureSchema(
                name: "invariants");

            // Create foundational_invariants table
            migrationBuilder.CreateTable(
                name: "foundational_invariants",
                schema: "invariants",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    invariant_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    category = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    enforcement_level = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    is_locked = table.Column<bool>(type: "boolean", nullable: false),
                    locked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    locked_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    validation_expression = table.Column<string>(type: "text", nullable: true),
                    violation_message = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: false),
                    violation_severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    violation_action = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    violation_count = table.Column<long>(type: "bigint", nullable: false),
                    last_violation_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    configuration_json = table.Column<string>(type: "jsonb", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    version = table.Column<int>(type: "integer", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_foundational_invariants", x => x.id);
                });

            // Create indexes for foundational_invariants
            migrationBuilder.CreateIndex(
                name: "IX_foundational_invariants_invariant_code",
                schema: "invariants",
                table: "foundational_invariants",
                column: "invariant_code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_foundational_invariants_category",
                schema: "invariants",
                table: "foundational_invariants",
                column: "category");

            migrationBuilder.CreateIndex(
                name: "IX_foundational_invariants_is_active",
                schema: "invariants",
                table: "foundational_invariants",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_foundational_invariants_enforcement_level",
                schema: "invariants",
                table: "foundational_invariants",
                column: "enforcement_level");

            // Create invariant_violations table
            migrationBuilder.CreateTable(
                name: "invariant_violations",
                schema: "invariants",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    invariant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    invariant_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    violated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    context = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    actor_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: true),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    transaction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    message = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    stack_trace = table.Column<string>(type: "text", nullable: true),
                    request_payload_json = table.Column<string>(type: "jsonb", nullable: true),
                    action_taken = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    is_resolved = table.Column<bool>(type: "boolean", nullable: false),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    resolution_notes = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    evidence_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_invariant_violations", x => x.id);
                    table.ForeignKey(
                        name: "FK_invariant_violations_foundational_invariants_invariant_id",
                        column: x => x.invariant_id,
                        principalSchema: "invariants",
                        principalTable: "foundational_invariants",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            // Create indexes for invariant_violations
            migrationBuilder.CreateIndex(
                name: "IX_invariant_violations_invariant_id",
                schema: "invariants",
                table: "invariant_violations",
                column: "invariant_id");

            migrationBuilder.CreateIndex(
                name: "IX_invariant_violations_violated_at",
                schema: "invariants",
                table: "invariant_violations",
                column: "violated_at");

            migrationBuilder.CreateIndex(
                name: "IX_invariant_violations_severity",
                schema: "invariants",
                table: "invariant_violations",
                column: "severity");

            migrationBuilder.CreateIndex(
                name: "IX_invariant_violations_is_resolved",
                schema: "invariants",
                table: "invariant_violations",
                column: "is_resolved");

            // Create axiomatic_state_machines table
            migrationBuilder.CreateTable(
                name: "axiomatic_state_machines",
                schema: "invariants",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    machine_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    current_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    previous_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    is_converged = table.Column<bool>(type: "boolean", nullable: false),
                    converged_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    terminal_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: true),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    state_definition_json = table.Column<string>(type: "jsonb", nullable: false),
                    transition_history_json = table.Column<string>(type: "jsonb", nullable: true),
                    context_json = table.Column<string>(type: "jsonb", nullable: true),
                    transition_count = table.Column<int>(type: "integer", nullable: false),
                    last_transition_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    is_locked = table.Column<bool>(type: "boolean", nullable: false),
                    locked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_axiomatic_state_machines", x => x.id);
                });

            // Create indexes for axiomatic_state_machines
            migrationBuilder.CreateIndex(
                name: "IX_axiomatic_state_machines_machine_code",
                schema: "invariants",
                table: "axiomatic_state_machines",
                column: "machine_code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_axiomatic_state_machines_current_state",
                schema: "invariants",
                table: "axiomatic_state_machines",
                column: "current_state");

            migrationBuilder.CreateIndex(
                name: "IX_axiomatic_state_machines_is_converged",
                schema: "invariants",
                table: "axiomatic_state_machines",
                column: "is_converged");

            // Create acknowledgement_events table
            migrationBuilder.CreateTable(
                name: "acknowledgement_events",
                schema: "invariants",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    ack_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    ack_type = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    source = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: false),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    amount = table.Column<decimal>(type: "numeric(20,2)", precision: 20, scale: 2, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    acknowledged_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    is_posted = table.Column<bool>(type: "boolean", nullable: false),
                    posted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    posting_sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    posting_sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    escalation_triggered = table.Column<bool>(type: "boolean", nullable: false),
                    escalation_level = table.Column<int>(type: "integer", nullable: true),
                    raw_payload_json = table.Column<string>(type: "jsonb", nullable: true),
                    evidence_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    beneficiary_account_ref = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_acknowledgement_events", x => x.id);
                });

            // Create indexes for acknowledgement_events
            migrationBuilder.CreateIndex(
                name: "IX_acknowledgement_events_ack_id",
                schema: "invariants",
                table: "acknowledgement_events",
                column: "ack_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_acknowledgement_events_kore_id",
                schema: "invariants",
                table: "acknowledgement_events",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_acknowledgement_events_uetr",
                schema: "invariants",
                table: "acknowledgement_events",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_acknowledgement_events_ack_type",
                schema: "invariants",
                table: "acknowledgement_events",
                column: "ack_type");

            migrationBuilder.CreateIndex(
                name: "IX_acknowledgement_events_is_posted",
                schema: "invariants",
                table: "acknowledgement_events",
                column: "is_posted");

            migrationBuilder.CreateIndex(
                name: "IX_acknowledgement_events_acknowledged_at",
                schema: "invariants",
                table: "acknowledgement_events",
                column: "acknowledged_at");

            // Create convergence_obligations table
            migrationBuilder.CreateTable(
                name: "convergence_obligations",
                schema: "invariants",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    obligation_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    obligation_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: false),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(20,2)", precision: 20, scale: 2, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    source_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    target_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    current_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    is_converged = table.Column<bool>(type: "boolean", nullable: false),
                    converged_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    escalation_triggered = table.Column<bool>(type: "boolean", nullable: false),
                    escalation_level = table.Column<int>(type: "integer", nullable: true),
                    escalation_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    acknowledgement_event_id = table.Column<Guid>(type: "uuid", nullable: true),
                    evidence_pack_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    context_json = table.Column<string>(type: "jsonb", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_convergence_obligations", x => x.id);
                });

            // Create indexes for convergence_obligations
            migrationBuilder.CreateIndex(
                name: "IX_convergence_obligations_obligation_id",
                schema: "invariants",
                table: "convergence_obligations",
                column: "obligation_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_convergence_obligations_kore_id",
                schema: "invariants",
                table: "convergence_obligations",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_convergence_obligations_uetr",
                schema: "invariants",
                table: "convergence_obligations",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_convergence_obligations_is_converged",
                schema: "invariants",
                table: "convergence_obligations",
                column: "is_converged");

            migrationBuilder.CreateIndex(
                name: "IX_convergence_obligations_sla_deadline",
                schema: "invariants",
                table: "convergence_obligations",
                column: "sla_deadline");

            migrationBuilder.CreateIndex(
                name: "IX_convergence_obligations_sla_breached",
                schema: "invariants",
                table: "convergence_obligations",
                column: "sla_breached");

            // Seed core invariants
            SeedCoreInvariants(migrationBuilder);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "convergence_obligations",
                schema: "invariants");

            migrationBuilder.DropTable(
                name: "acknowledgement_events",
                schema: "invariants");

            migrationBuilder.DropTable(
                name: "axiomatic_state_machines",
                schema: "invariants");

            migrationBuilder.DropTable(
                name: "invariant_violations",
                schema: "invariants");

            migrationBuilder.DropTable(
                name: "foundational_invariants",
                schema: "invariants");
        }

        private void SeedCoreInvariants(MigrationBuilder migrationBuilder)
        {
            var now = DateTime.UtcNow;

            // Axiom 1: No action without identity
            migrationBuilder.InsertData(
                schema: "invariants",
                table: "foundational_invariants",
                columns: new[] { "id", "invariant_code", "name", "description", "category", "enforcement_level", "is_active", "is_locked", "violation_message", "violation_severity", "violation_action", "violation_count", "version", "created_at" },
                values: new object[] { new Guid(RandomNumberGenerator.GetBytes(16)), "FIL-001-IDENTITY", "No Action Without Identity", "Every action in the system must be associated with a verified identity. Anonymous or unidentified actions are prohibited.", "IDENTITY", "BOTH", true, false, "Action rejected: No valid identity provided", "CRITICAL", "REJECT", 0L, 1, now });

            // Axiom 2: No state change without authority
            migrationBuilder.InsertData(
                schema: "invariants",
                table: "foundational_invariants",
                columns: new[] { "id", "invariant_code", "name", "description", "category", "enforcement_level", "is_active", "is_locked", "violation_message", "violation_severity", "violation_action", "violation_count", "version", "created_at" },
                values: new object[] { new Guid(RandomNumberGenerator.GetBytes(16)), "FIL-002-AUTHORITY", "No State Change Without Authority", "State changes require cryptographically verifiable, scoped permissions. Unauthorized modifications are blocked.", "AUTHORITY", "BOTH", true, false, "State change rejected: Insufficient authority", "CRITICAL", "REJECT", 0L, 1, now });

            // Axiom 3: No ledger entry without ownership
            migrationBuilder.InsertData(
                schema: "invariants",
                table: "foundational_invariants",
                columns: new[] { "id", "invariant_code", "name", "description", "category", "enforcement_level", "is_active", "is_locked", "violation_message", "violation_severity", "violation_action", "violation_count", "version", "created_at" },
                values: new object[] { new Guid(RandomNumberGenerator.GetBytes(16)), "FIL-003-OWNERSHIP", "No Ledger Entry Without Ownership", "Every ledger entry must have a clear, verifiable owner. Orphaned or unowned entries are prohibited.", "OWNERSHIP", "BOTH", true, false, "Ledger entry rejected: No ownership established", "CRITICAL", "REJECT", 0L, 1, now });

            // Axiom 4: Acknowledged value cannot be suppressed
            migrationBuilder.InsertData(
                schema: "invariants",
                table: "foundational_invariants",
                columns: new[] { "id", "invariant_code", "name", "description", "category", "enforcement_level", "is_active", "is_locked", "violation_message", "violation_severity", "violation_action", "violation_count", "version", "created_at" },
                values: new object[] { new Guid(RandomNumberGenerator.GetBytes(16)), "FIL-004-ACKNOWLEDGEMENT", "Acknowledged Value Cannot Be Suppressed", "Once a payment rail acknowledges receipt, the value is treated as real and owned. Suppression attempts trigger immediate escalation.", "ACKNOWLEDGEMENT", "RUNTIME", true, false, "Acknowledgement suppression detected: Escalating immediately", "CRITICAL", "ESCALATE", 0L, 1, now });

            // Axiom 5: Outcomes converge deterministically
            migrationBuilder.InsertData(
                schema: "invariants",
                table: "foundational_invariants",
                columns: new[] { "id", "invariant_code", "name", "description", "category", "enforcement_level", "is_active", "is_locked", "violation_message", "violation_severity", "violation_action", "violation_count", "version", "created_at" },
                values: new object[] { new Guid(RandomNumberGenerator.GetBytes(16)), "FIL-005-CONVERGENCE", "Outcomes Converge Deterministically", "Every acknowledged transaction must converge to a terminal state. Indefinite pending states are prohibited.", "CONVERGENCE", "RUNTIME", true, false, "Convergence failure detected: Initiating forced convergence", "CRITICAL", "ESCALATE", 0L, 1, now });

            // Additional Invariant 6: Immutability
            migrationBuilder.InsertData(
                schema: "invariants",
                table: "foundational_invariants",
                columns: new[] { "id", "invariant_code", "name", "description", "category", "enforcement_level", "is_active", "is_locked", "violation_message", "violation_severity", "violation_action", "violation_count", "version", "created_at" },
                values: new object[] { new Guid(RandomNumberGenerator.GetBytes(16)), "FIL-006-IMMUTABILITY", "No Rollback Only Append", "Ledger entries are immutable. Retroactive mutations and post-ACK reclassifications are prohibited. Only append operations allowed.", "IMMUTABILITY", "BOTH", true, false, "Immutability violation: Retroactive mutation blocked", "CRITICAL", "REJECT", 0L, 1, now });

            // Additional Invariant 7: Auditability
            migrationBuilder.InsertData(
                schema: "invariants",
                table: "foundational_invariants",
                columns: new[] { "id", "invariant_code", "name", "description", "category", "enforcement_level", "is_active", "is_locked", "violation_message", "violation_severity", "violation_action", "violation_count", "version", "created_at" },
                values: new object[] { new Guid(RandomNumberGenerator.GetBytes(16)), "FIL-007-AUDITABILITY", "Continuous Auditability", "All state changes must be auditable with cryptographic proofs. Unauditable operations are prohibited.", "AUDITABILITY", "BOTH", true, false, "Auditability violation: Operation cannot be proven", "HIGH", "REJECT", 0L, 1, now });

            // Additional Invariant 8: Determinism
            migrationBuilder.InsertData(
                schema: "invariants",
                table: "foundational_invariants",
                columns: new[] { "id", "invariant_code", "name", "description", "category", "enforcement_level", "is_active", "is_locked", "violation_message", "violation_severity", "violation_action", "violation_count", "version", "created_at" },
                values: new object[] { new Guid(RandomNumberGenerator.GetBytes(16)), "FIL-008-DETERMINISM", "Deterministic Execution", "System behavior must be deterministic and reproducible. Non-deterministic outcomes are prohibited.", "DETERMINISM", "BOTH", true, false, "Determinism violation: Non-deterministic behavior detected", "HIGH", "REJECT", 0L, 1, now });
        }
    }
}
