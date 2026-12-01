-- KoreNet SQL Server initialization script
-- Creates per-module databases for local development

IF DB_ID('korenet_persistence') IS NULL CREATE DATABASE korenet_persistence;
IF DB_ID('korenet_onboarding') IS NULL CREATE DATABASE korenet_onboarding;
IF DB_ID('korenet_topology') IS NULL CREATE DATABASE korenet_topology;
IF DB_ID('korenet_swift') IS NULL CREATE DATABASE korenet_swift;
IF DB_ID('korenet_monitoring') IS NULL CREATE DATABASE korenet_monitoring;
IF DB_ID('korenet_fx') IS NULL CREATE DATABASE korenet_fx;
IF DB_ID('korenet_auth') IS NULL CREATE DATABASE korenet_auth;
IF DB_ID('korenet_repair') IS NULL CREATE DATABASE korenet_repair;
IF DB_ID('korenet_webhooks') IS NULL CREATE DATABASE korenet_webhooks;
IF DB_ID('korenet_tenants') IS NULL CREATE DATABASE korenet_tenants;
IF DB_ID('korenet_audit') IS NULL CREATE DATABASE korenet_audit;
IF DB_ID('korenet_scheduler') IS NULL CREATE DATABASE korenet_scheduler;
IF DB_ID('korenet_compliance_reports') IS NULL CREATE DATABASE korenet_compliance_reports;
IF DB_ID('korenet_batch') IS NULL CREATE DATABASE korenet_batch;
IF DB_ID('korenet_grpc') IS NULL CREATE DATABASE korenet_grpc;
IF DB_ID('korenet_rate_limiter') IS NULL CREATE DATABASE korenet_rate_limiter;
IF DB_ID('korenet_pipeline') IS NULL CREATE DATABASE korenet_pipeline;
IF DB_ID('korenet_grpc_client') IS NULL CREATE DATABASE korenet_grpc_client;
IF DB_ID('korenet_vault') IS NULL CREATE DATABASE korenet_vault;
IF DB_ID('korenet_settlements') IS NULL CREATE DATABASE korenet_settlements;
