DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'finality') THEN
        CREATE SCHEMA finality;
    END IF;
END $EF$;
CREATE TABLE IF NOT EXISTS finality."__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'finality') THEN
            CREATE SCHEMA finality;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE TABLE finality.payment_finality (
        id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        correlation_id uuid NOT NULL,
        uetr uuid,
        trn character varying(50),
        current_state character varying(50) NOT NULL,
        previous_state character varying(50),
        state_entered_at timestamp with time zone NOT NULL,
        rail character varying(20) NOT NULL,
        amount numeric(38,4) NOT NULL,
        currency character varying(3) NOT NULL,
        value_date timestamp with time zone,
        booking_class character varying(30) NOT NULL,
        posting_gl_account character varying(50),
        subledger_target character varying(100),
        asset_classification character varying(30),
        legal_ownership_class character varying(50),
        compliance_state character varying(30) NOT NULL,
        interbank_settled boolean NOT NULL,
        interbank_settled_at timestamp with time zone,
        interbank_settlement_ref character varying(100),
        processor_reference character varying(100),
        instruction_accepted_at timestamp with time zone,
        nostro_confirmed boolean NOT NULL,
        nostro_confirmed_at timestamp with time zone,
        nostro_account_ref character varying(100),
        nostro_statement_ref character varying(100),
        settlement_reference character varying(100),
        settlement_system character varying(50),
        settlement_artifact_type character varying(50),
        settlement_artifact_hash character varying(128),
        treasury_booked boolean NOT NULL,
        treasury_booked_at timestamp with time zone,
        treasury_booking_ref character varying(100),
        gl_posted boolean NOT NULL,
        gl_posted_at timestamp with time zone,
        gl_posting_ref character varying(100),
        subledger_posted boolean NOT NULL,
        subledger_posted_at timestamp with time zone,
        subledger_posting_ref character varying(100),
        reconciled boolean NOT NULL,
        reconciled_at timestamp with time zone,
        reconciliation_ref character varying(100),
        nostro_gl_balanced boolean NOT NULL,
        gl_subledger_balanced boolean NOT NULL,
        economically_final boolean NOT NULL,
        economically_final_at timestamp with time zone,
        client_can_withdraw boolean NOT NULL,
        client_can_pledge boolean NOT NULL,
        funds_visible_in_portal boolean NOT NULL,
        funds_not_reversible boolean NOT NULL,
        legal_ownership_established boolean NOT NULL,
        legal_ownership_at timestamp with time zone,
        legal_ownership_ref character varying(100),
        legal_ownership_established_at timestamp with time zone,
        customer_status_frozen boolean NOT NULL,
        sla_interbank_deadline timestamp with time zone,
        interbank_sla_deadline timestamp with time zone,
        sla_gl_posting_deadline timestamp with time zone,
        gl_posting_sla_deadline timestamp with time zone,
        sla_subledger_deadline timestamp with time zone,
        subledger_sla_deadline timestamp with time zone,
        sla_reconciliation_deadline timestamp with time zone,
        reconciliation_sla_deadline timestamp with time zone,
        sla_breached boolean NOT NULL,
        sla_breach_type character varying(50),
        sla_breached_at timestamp with time zone,
        escalation_level integer NOT NULL,
        escalated_at timestamp with time zone,
        source_vault_id character varying(100),
        target_vault_id character varying(100),
        sender_institution character varying(11),
        receiver_institution character varying(11),
        beneficiary_name character varying(255),
        beneficiary_account character varying(100),
        customer_id character varying(100),
        settlement_artifact_data bytea,
        imad character varying(50),
        omad character varying(50),
        chips_ref character varying(50),
        legal_basis character varying(100),
        is_visible_in_portal boolean,
        portal_visibility_updated_at timestamp with time zone,
        transition_count integer NOT NULL,
        evidence_pack_id uuid,
        booking_instruction_id uuid,
        reconciliation_record_id uuid,
        audit_hash character varying(128),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_payment_finality" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE TABLE finality.booking_instruction (
        id uuid NOT NULL,
        payment_finality_id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        correlation_id uuid NOT NULL,
        posting_gl_account character varying(50) NOT NULL,
        subledger_target character varying(100) NOT NULL,
        asset_classification character varying(30) NOT NULL,
        legal_ownership_class character varying(50) NOT NULL,
        compliance_state character varying(30) NOT NULL,
        booking_class character varying(30) NOT NULL,
        requires_human_review boolean NOT NULL,
        human_review_completed boolean NOT NULL,
        reviewed_by character varying(100),
        reviewed_at timestamp with time zone,
        review_notes character varying(1000),
        human_review_reason character varying(500),
        amount numeric(38,4) NOT NULL,
        currency character varying(3) NOT NULL,
        value_date timestamp with time zone,
        status character varying(30) NOT NULL,
        validated boolean NOT NULL,
        validated_at timestamp with time zone,
        validation_errors jsonb,
        approved boolean NOT NULL,
        approved_by character varying(100),
        approved_at timestamp with time zone,
        rejection_reason character varying(500),
        executed boolean NOT NULL,
        executed_at timestamp with time zone,
        gl_posting_ref character varying(100),
        subledger_posting_ref character varying(100),
        source character varying(50),
        source_reference character varying(100),
        originator_name character varying(255),
        originator_account character varying(100),
        beneficiary_name character varying(255),
        beneficiary_account character varying(100),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_booking_instruction" PRIMARY KEY (id),
        CONSTRAINT "FK_booking_instruction_payment_finality_payment_finality_id" FOREIGN KEY (payment_finality_id) REFERENCES finality.payment_finality (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE TABLE finality.payment_finality_transition (
        id uuid NOT NULL,
        payment_finality_id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        correlation_id uuid NOT NULL,
        from_state character varying(50) NOT NULL,
        to_state character varying(50) NOT NULL,
        trigger character varying(100) NOT NULL,
        transitioned_at timestamp with time zone NOT NULL,
        actor character varying(255) NOT NULL,
        actor_type character varying(30) NOT NULL,
        settlement_artifact_ref character varying(255),
        settlement_artifact_type character varying(50),
        gl_posting_ref character varying(100),
        subledger_posting_ref character varying(100),
        reconciliation_ref character varying(100),
        evidence_refs jsonb,
        evidence_hash character varying(64),
        validated boolean NOT NULL,
        validated_at timestamp with time zone,
        validation_result character varying(20),
        validation_errors jsonb,
        lick_signature_id uuid,
        lick_signature_hash character varying(128),
        lick_signature_at timestamp with time zone,
        reason character varying(500),
        transition_reason character varying(500),
        triggered_by character varying(255),
        evidence_json jsonb,
        audit_hash character varying(128),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_payment_finality_transition" PRIMARY KEY (id),
        CONSTRAINT "FK_payment_finality_transition_payment_finality_payment_finali~" FOREIGN KEY (payment_finality_id) REFERENCES finality.payment_finality (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE TABLE finality.reconciliation_record (
        id uuid NOT NULL,
        payment_finality_id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        correlation_id uuid NOT NULL,
        reconciliation_type character varying(30) NOT NULL,
        nostro_account_ref character varying(100),
        nostro_balance numeric(38,4),
        nostro_balance_at timestamp with time zone,
        nostro_statement_ref character varying(100),
        gl_account_ref character varying(50),
        gl_balance numeric(38,4),
        gl_balance_at timestamp with time zone,
        gl_posting_ref character varying(100),
        subledger_account_ref character varying(100),
        subledger_balance numeric(38,4),
        subledger_balance_at timestamp with time zone,
        subledger_posting_ref character varying(100),
        subledger_sum numeric(38,4),
        status character varying(30) NOT NULL,
        has_mismatch boolean NOT NULL,
        nostro_gl_mismatch boolean NOT NULL,
        nostro_gl_difference numeric(38,4),
        gl_subledger_mismatch boolean NOT NULL,
        gl_subledger_difference numeric(38,4),
        reconciled_at timestamp with time zone,
        exception_created boolean NOT NULL,
        exception_id uuid,
        exception_type character varying(50),
        exception_description character varying(500),
        exception_aging_start timestamp with time zone,
        exception_aging_minutes integer,
        exception_sla_deadline timestamp with time zone,
        exception_sla_breached boolean NOT NULL,
        resolved boolean NOT NULL,
        resolved_at timestamp with time zone,
        resolution_type character varying(30),
        resolution_ref character varying(100),
        resolution_notes character varying(1000),
        resolved_by character varying(100),
        settlement_artifact_ref character varying(255),
        settlement_artifact_type character varying(50),
        settlement_artifact_hash character varying(64),
        settlement_artifact_verified boolean NOT NULL,
        currency character varying(3) NOT NULL,
        metadata_json jsonb,
        audit_hash character varying(128),
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_reconciliation_record" PRIMARY KEY (id),
        CONSTRAINT "FK_reconciliation_record_payment_finality_payment_finality_id" FOREIGN KEY (payment_finality_id) REFERENCES finality.payment_finality (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE TABLE finality.sentinel_alert (
        id uuid NOT NULL,
        payment_finality_id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        correlation_id uuid NOT NULL,
        sentinel_type character varying(30) NOT NULL,
        alert_type character varying(50) NOT NULL,
        severity character varying(20) NOT NULL,
        title character varying(255) NOT NULL,
        description character varying(2000),
        expected_state character varying(50),
        actual_state character varying(50),
        sla_deadline timestamp with time zone,
        sla_breach_minutes integer,
        status character varying(30) NOT NULL,
        escalation_level integer NOT NULL,
        escalation_target character varying(30),
        escalated_at timestamp with time zone,
        escalation_acknowledged boolean NOT NULL,
        escalation_acknowledged_by character varying(100),
        escalation_acknowledged_at timestamp with time zone,
        downstream_blocked boolean NOT NULL,
        downstream_blocked_at timestamp with time zone,
        customer_status_frozen boolean NOT NULL,
        customer_status_frozen_at timestamp with time zone,
        ops_incident_generated boolean NOT NULL,
        ops_incident_id character varying(100),
        evidence_pack_generated boolean NOT NULL,
        evidence_pack_id uuid,
        resolved boolean NOT NULL,
        resolved_at timestamp with time zone,
        resolution_type character varying(30),
        resolution_notes character varying(1000),
        resolved_by character varying(100),
        monitored_artifact character varying(100),
        monitored_artifact_type character varying(50),
        last_checked_at timestamp with time zone,
        check_count integer NOT NULL,
        next_check_at timestamp with time zone,
        metadata_json jsonb,
        audit_hash character varying(128),
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_sentinel_alert" PRIMARY KEY (id),
        CONSTRAINT "FK_sentinel_alert_payment_finality_payment_finality_id" FOREIGN KEY (payment_finality_id) REFERENCES finality.payment_finality (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_booking_instruction_created_at" ON finality.booking_instruction (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_booking_instruction_kore_id" ON finality.booking_instruction (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_booking_instruction_payment_finality_id" ON finality.booking_instruction (payment_finality_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_booking_instruction_status" ON finality.booking_instruction (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_payment_finality_created_at" ON finality.payment_finality (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_payment_finality_current_state" ON finality.payment_finality (current_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_payment_finality_economically_final" ON finality.payment_finality (economically_final);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE UNIQUE INDEX "IX_payment_finality_kore_id" ON finality.payment_finality (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_payment_finality_rail_current_state" ON finality.payment_finality (rail, current_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_payment_finality_uetr" ON finality.payment_finality (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_payment_finality_transition_correlation_id" ON finality.payment_finality_transition (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_payment_finality_transition_payment_finality_id" ON finality.payment_finality_transition (payment_finality_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_payment_finality_transition_to_state" ON finality.payment_finality_transition (to_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_payment_finality_transition_transitioned_at" ON finality.payment_finality_transition (transitioned_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_reconciliation_record_created_at" ON finality.reconciliation_record (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_reconciliation_record_has_mismatch" ON finality.reconciliation_record (has_mismatch);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_reconciliation_record_kore_id" ON finality.reconciliation_record (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_reconciliation_record_payment_finality_id" ON finality.reconciliation_record (payment_finality_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_reconciliation_record_reconciliation_type" ON finality.reconciliation_record (reconciliation_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_reconciliation_record_status" ON finality.reconciliation_record (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_sentinel_alert_alert_type" ON finality.sentinel_alert (alert_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_sentinel_alert_created_at" ON finality.sentinel_alert (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_sentinel_alert_escalation_level" ON finality.sentinel_alert (escalation_level);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_sentinel_alert_kore_id" ON finality.sentinel_alert (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_sentinel_alert_payment_finality_id" ON finality.sentinel_alert (payment_finality_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_sentinel_alert_sentinel_type" ON finality.sentinel_alert (sentinel_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    CREATE INDEX "IX_sentinel_alert_status" ON finality.sentinel_alert (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260127020133_AddPaymentFinalityEntityProperties') THEN
    INSERT INTO finality."__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260127020133_AddPaymentFinalityEntityProperties', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203935_SyncAllPendingModelChanges') THEN
    INSERT INTO finality."__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214203935_SyncAllPendingModelChanges', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214214620_EFSyncUpdate') THEN
    INSERT INTO finality."__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214214620_EFSyncUpdate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260217034341_WorldExpertEnhancement') THEN
    INSERT INTO finality."__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260217034341_WorldExpertEnhancement', '9.0.0');
    END IF;
END $EF$;
COMMIT;

