CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'sentinel_internal') THEN
            CREATE SCHEMA sentinel_internal;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'sentinel') THEN
            CREATE SCHEMA sentinel;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE TABLE sentinel_internal.pattern_tracker (
        id uuid NOT NULL,
        rail_type integer NOT NULL,
        counterparty character varying(255) NOT NULL,
        amount_band character varying(50) NOT NULL,
        pattern_type character varying(100) NOT NULL,
        occurrence_count bigint NOT NULL,
        occurrences_24h integer NOT NULL,
        occurrences_7d integer NOT NULL,
        occurrences_30d integer NOT NULL,
        avg_delay_seconds double precision,
        max_delay_seconds bigint,
        min_delay_seconds bigint,
        stddev_delay_seconds double precision,
        delay_frequency double precision,
        first_occurrence_at timestamp with time zone NOT NULL,
        last_occurrence_at timestamp with time zone NOT NULL,
        is_flagged boolean NOT NULL,
        flag_reason character varying(500),
        flagged_at timestamp with time zone,
        flag_threshold double precision,
        sample_transaction_ids_json jsonb,
        trend_direction integer NOT NULL,
        trend_percentage_7d double precision,
        statistics_json jsonb,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        CONSTRAINT "PK_pattern_tracker" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE TABLE sentinel.sentinel_transaction (
        id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        amount numeric(20,4) NOT NULL,
        currency character varying(3) NOT NULL,
        rail_type integer NOT NULL,
        direction integer NOT NULL,
        external_primary_reference character varying(255),
        uetr uuid,
        bank_reference character varying(100),
        provider_reference character varying(100),
        current_state integer NOT NULL,
        state_version integer NOT NULL,
        source_vault_id character varying(100),
        target_vault_id character varying(100),
        sender_institution character varying(255),
        sender_bic character varying(11),
        receiver_institution character varying(255),
        receiver_bic character varying(11),
        beneficiary_name character varying(255),
        beneficiary_account character varying(100),
        originator_name character varying(255),
        originator_account character varying(100),
        counterparty character varying(255),
        value_date timestamp with time zone,
        remittance_info character varying(1000),
        correlation_id uuid NOT NULL,
        escalation_tier integer NOT NULL,
        is_frozen boolean NOT NULL,
        freeze_reason character varying(500),
        frozen_at timestamp with time zone,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_sentinel_transaction" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE TABLE sentinel_internal.divergence_record (
        id uuid NOT NULL,
        transaction_id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        intended_state integer NOT NULL,
        observed_state integer NOT NULL,
        detected_at timestamp with time zone NOT NULL,
        duration_seconds bigint,
        resolved_at timestamp with time zone,
        is_active boolean NOT NULL,
        rail_type integer NOT NULL,
        counterparty character varying(255),
        amount_band character varying(50),
        amount numeric(20,4),
        currency character varying(3),
        root_cause character varying(1000),
        correlation_id uuid NOT NULL,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        CONSTRAINT "PK_divergence_record" PRIMARY KEY (id),
        CONSTRAINT "FK_divergence_record_sentinel_transaction_transaction_id" FOREIGN KEY (transaction_id) REFERENCES sentinel.sentinel_transaction (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE TABLE sentinel.external_observation (
        id uuid NOT NULL,
        transaction_id uuid NOT NULL,
        evidence_type integer NOT NULL,
        source integer NOT NULL,
        observed_at timestamp with time zone NOT NULL,
        received_at timestamp with time zone NOT NULL,
        payload_hash character varying(64) NOT NULL,
        raw_payload bytea,
        content_type character varying(100),
        payload_size_bytes bigint NOT NULL,
        external_reference character varying(255),
        is_parsed boolean NOT NULL,
        parsed_data_json jsonb,
        parse_error character varying(1000),
        qualifies_for_transition boolean NOT NULL,
        correlation_id uuid NOT NULL,
        source_ip character varying(45),
        user_agent character varying(500),
        is_system_generated boolean NOT NULL,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_external_observation" PRIMARY KEY (id),
        CONSTRAINT "FK_external_observation_sentinel_transaction_transaction_id" FOREIGN KEY (transaction_id) REFERENCES sentinel.sentinel_transaction (id) ON DELETE RESTRICT
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE TABLE sentinel.incident_pack (
        id uuid NOT NULL,
        transaction_id uuid NOT NULL,
        pack_type character varying(50) NOT NULL,
        escalation_tier integer NOT NULL,
        generated_at timestamp with time zone NOT NULL,
        pack_hash character varying(64) NOT NULL,
        json_content jsonb NOT NULL,
        pdf_content bytea,
        pdf_size_bytes bigint,
        pdf_blob_path character varying(500),
        transaction_summary character varying(4000) NOT NULL,
        state_timeline_json jsonb NOT NULL,
        evidence_table_json jsonb NOT NULL,
        missing_evidence_json jsonb NOT NULL,
        factual_ask character varying(2000) NOT NULL,
        target_entity character varying(255),
        target_contact_email character varying(255),
        is_sent boolean NOT NULL,
        sent_at timestamp with time zone,
        sent_by character varying(255),
        correlation_id uuid NOT NULL,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_incident_pack" PRIMARY KEY (id),
        CONSTRAINT "FK_incident_pack_sentinel_transaction_transaction_id" FOREIGN KEY (transaction_id) REFERENCES sentinel.sentinel_transaction (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE TABLE sentinel.expected_evidence (
        id uuid NOT NULL,
        transaction_id uuid NOT NULL,
        evidence_type integer NOT NULL,
        status integer NOT NULL,
        due_by_utc timestamp with time zone NOT NULL,
        sla_minutes integer NOT NULL,
        rail_type integer NOT NULL,
        sla_profile character varying(100) NOT NULL,
        observed_evidence_id uuid,
        observed_at timestamp with time zone,
        status_updated_at timestamp with time zone,
        timeout_breach_recorded boolean NOT NULL,
        timeout_breach_evidence_id uuid,
        timeout_breach_at timestamp with time zone,
        correlation_id uuid NOT NULL,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        CONSTRAINT "PK_expected_evidence" PRIMARY KEY (id),
        CONSTRAINT "FK_expected_evidence_external_observation_observed_evidence_id" FOREIGN KEY (observed_evidence_id) REFERENCES sentinel.external_observation (id) ON DELETE RESTRICT,
        CONSTRAINT "FK_expected_evidence_external_observation_timeout_breach_evide~" FOREIGN KEY (timeout_breach_evidence_id) REFERENCES sentinel.external_observation (id) ON DELETE RESTRICT,
        CONSTRAINT "FK_expected_evidence_sentinel_transaction_transaction_id" FOREIGN KEY (transaction_id) REFERENCES sentinel.sentinel_transaction (id) ON DELETE RESTRICT
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE TABLE sentinel.transaction_state_transition (
        id uuid NOT NULL,
        transaction_id uuid NOT NULL,
        from_state integer NOT NULL,
        to_state integer NOT NULL,
        state_version integer NOT NULL,
        evidence_id uuid,
        timeout_evidence_id uuid,
        trigger character varying(100) NOT NULL,
        actor character varying(255) NOT NULL,
        transitioned_at timestamp with time zone NOT NULL,
        correlation_id uuid NOT NULL,
        reason character varying(1000),
        record_hash character varying(64) NOT NULL,
        previous_record_hash character varying(64),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_transaction_state_transition" PRIMARY KEY (id),
        CONSTRAINT "FK_transaction_state_transition_external_observation_evidence_~" FOREIGN KEY (evidence_id) REFERENCES sentinel.external_observation (id) ON DELETE RESTRICT,
        CONSTRAINT "FK_transaction_state_transition_external_observation_timeout_e~" FOREIGN KEY (timeout_evidence_id) REFERENCES sentinel.external_observation (id) ON DELETE RESTRICT,
        CONSTRAINT "FK_transaction_state_transition_sentinel_transaction_transacti~" FOREIGN KEY (transaction_id) REFERENCES sentinel.sentinel_transaction (id) ON DELETE RESTRICT
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE TABLE sentinel.escalation_task (
        id uuid NOT NULL,
        transaction_id uuid NOT NULL,
        task_type integer NOT NULL,
        status integer NOT NULL,
        severity integer NOT NULL,
        escalation_tier integer NOT NULL,
        description character varying(2000) NOT NULL,
        due_by_utc timestamp with time zone,
        assigned_to character varying(255),
        target_entity character varying(255),
        target_contact_email character varying(255),
        trigger_evidence_id uuid,
        trigger_expected_evidence_id uuid,
        incident_pack_id uuid,
        started_at timestamp with time zone,
        completed_at timestamp with time zone,
        completion_notes character varying(2000),
        failure_reason character varying(1000),
        retry_count integer NOT NULL,
        max_retries integer NOT NULL,
        requires_approval boolean NOT NULL,
        approved_by character varying(255),
        approved_at timestamp with time zone,
        correlation_id uuid NOT NULL,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        CONSTRAINT "PK_escalation_task" PRIMARY KEY (id),
        CONSTRAINT "FK_escalation_task_expected_evidence_trigger_expected_evidence~" FOREIGN KEY (trigger_expected_evidence_id) REFERENCES sentinel.expected_evidence (id) ON DELETE RESTRICT,
        CONSTRAINT "FK_escalation_task_external_observation_trigger_evidence_id" FOREIGN KEY (trigger_evidence_id) REFERENCES sentinel.external_observation (id) ON DELETE RESTRICT,
        CONSTRAINT "FK_escalation_task_incident_pack_incident_pack_id" FOREIGN KEY (incident_pack_id) REFERENCES sentinel.incident_pack (id) ON DELETE RESTRICT,
        CONSTRAINT "FK_escalation_task_sentinel_transaction_transaction_id" FOREIGN KEY (transaction_id) REFERENCES sentinel.sentinel_transaction (id) ON DELETE RESTRICT
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE TABLE sentinel.sentinel_event (
        id uuid NOT NULL,
        transaction_id uuid,
        event_type integer NOT NULL,
        severity integer NOT NULL,
        occurred_at timestamp with time zone NOT NULL,
        description character varying(2000) NOT NULL,
        actor character varying(255) NOT NULL,
        correlation_id uuid NOT NULL,
        evidence_id uuid,
        state_transition_id uuid,
        escalation_task_id uuid,
        kore_id character varying(100),
        previous_state integer,
        new_state integer,
        escalation_tier integer,
        event_hash character varying(64) NOT NULL,
        event_data_json jsonb,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_sentinel_event" PRIMARY KEY (id),
        CONSTRAINT "FK_sentinel_event_external_observation_evidence_id" FOREIGN KEY (evidence_id) REFERENCES sentinel.external_observation (id),
        CONSTRAINT "FK_sentinel_event_sentinel_transaction_transaction_id" FOREIGN KEY (transaction_id) REFERENCES sentinel.sentinel_transaction (id) ON DELETE RESTRICT,
        CONSTRAINT "FK_sentinel_event_transaction_state_transition_state_transitio~" FOREIGN KEY (state_transition_id) REFERENCES sentinel.transaction_state_transition (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_divergence_record_detected_at" ON sentinel_internal.divergence_record (detected_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_divergence_record_intended_state" ON sentinel_internal.divergence_record (intended_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_divergence_record_observed_state" ON sentinel_internal.divergence_record (observed_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_divergence_record_rail_type" ON sentinel_internal.divergence_record (rail_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_divergence_record_transaction_id" ON sentinel_internal.divergence_record (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_escalation_task_created_at" ON sentinel.escalation_task (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_escalation_task_due_by_utc" ON sentinel.escalation_task (due_by_utc);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_escalation_task_incident_pack_id" ON sentinel.escalation_task (incident_pack_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_escalation_task_severity" ON sentinel.escalation_task (severity);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_escalation_task_status" ON sentinel.escalation_task (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_escalation_task_task_type" ON sentinel.escalation_task (task_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_escalation_task_transaction_id" ON sentinel.escalation_task (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_escalation_task_trigger_evidence_id" ON sentinel.escalation_task (trigger_evidence_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_escalation_task_trigger_expected_evidence_id" ON sentinel.escalation_task (trigger_expected_evidence_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_expected_evidence_due_by_utc" ON sentinel.expected_evidence (due_by_utc);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_expected_evidence_evidence_type" ON sentinel.expected_evidence (evidence_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_expected_evidence_observed_evidence_id" ON sentinel.expected_evidence (observed_evidence_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_expected_evidence_status" ON sentinel.expected_evidence (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_expected_evidence_timeout_breach_evidence_id" ON sentinel.expected_evidence (timeout_breach_evidence_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_expected_evidence_transaction_id" ON sentinel.expected_evidence (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_expected_evidence_txn_type" ON sentinel.expected_evidence (transaction_id, evidence_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_external_observation_dedup" ON sentinel.external_observation (transaction_id, evidence_type, payload_hash);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_external_observation_evidence_type" ON sentinel.external_observation (evidence_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_external_observation_observed_at" ON sentinel.external_observation (observed_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_external_observation_payload_hash" ON sentinel.external_observation (payload_hash);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_external_observation_source" ON sentinel.external_observation (source);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_external_observation_transaction_id" ON sentinel.external_observation (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_incident_pack_generated_at" ON sentinel.incident_pack (generated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_incident_pack_pack_hash" ON sentinel.incident_pack (pack_hash);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_incident_pack_pack_type" ON sentinel.incident_pack (pack_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_incident_pack_transaction_id" ON sentinel.incident_pack (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_pattern_tracker_amount_band" ON sentinel_internal.pattern_tracker (amount_band);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_pattern_tracker_composite" ON sentinel_internal.pattern_tracker (rail_type, counterparty, amount_band, pattern_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_pattern_tracker_counterparty" ON sentinel_internal.pattern_tracker (counterparty);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_pattern_tracker_last_occurrence_at" ON sentinel_internal.pattern_tracker (last_occurrence_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_pattern_tracker_pattern_type" ON sentinel_internal.pattern_tracker (pattern_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_pattern_tracker_rail_type" ON sentinel_internal.pattern_tracker (rail_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_sentinel_event_correlation_id" ON sentinel.sentinel_event (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_sentinel_event_event_type" ON sentinel.sentinel_event (event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_sentinel_event_evidence_id" ON sentinel.sentinel_event (evidence_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_sentinel_event_occurred_at" ON sentinel.sentinel_event (occurred_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_sentinel_event_severity" ON sentinel.sentinel_event (severity);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_sentinel_event_state_transition_id" ON sentinel.sentinel_event (state_transition_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_sentinel_event_transaction_id" ON sentinel.sentinel_event (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_sentinel_transaction_created_at" ON sentinel.sentinel_transaction (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_sentinel_transaction_current_state" ON sentinel.sentinel_transaction (current_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_sentinel_transaction_direction" ON sentinel.sentinel_transaction (direction);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_sentinel_transaction_external_primary_reference" ON sentinel.sentinel_transaction (external_primary_reference);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_sentinel_transaction_kore_id" ON sentinel.sentinel_transaction (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_sentinel_transaction_rail_type" ON sentinel.sentinel_transaction (rail_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_transaction_state_transition_correlation_id" ON sentinel.transaction_state_transition (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_transaction_state_transition_evidence_id" ON sentinel.transaction_state_transition (evidence_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_transaction_state_transition_timeout_evidence_id" ON sentinel.transaction_state_transition (timeout_evidence_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_transaction_state_transition_to_state" ON sentinel.transaction_state_transition (to_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_transaction_state_transition_transaction_id" ON sentinel.transaction_state_transition (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    CREATE INDEX "IX_transaction_state_transition_transitioned_at" ON sentinel.transaction_state_transition (transitioned_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214204217_InitialCreate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214204217_InitialCreate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214646_EFSyncUpdate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214214646_EFSyncUpdate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034415_WorldExpertEnhancement') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260217034415_WorldExpertEnhancement', '9.0.0');
    END IF;
END $EF$;
COMMIT;

