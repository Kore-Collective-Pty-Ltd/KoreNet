-- KoreNet SQL Server initialization script
-- Creates the canonical consolidated database plus compatibility module databases for local development

IF DB_ID('KoreNetProd') IS NULL CREATE DATABASE KoreNetProd;
GO

IF DB_ID('korenet_persistence') IS NULL CREATE DATABASE korenet_persistence;
GO
IF DB_ID('korenet_onboarding') IS NULL CREATE DATABASE korenet_onboarding;
GO
IF DB_ID('korenet_topology') IS NULL CREATE DATABASE korenet_topology;
GO
IF DB_ID('korenet_swift') IS NULL CREATE DATABASE korenet_swift;
GO
IF DB_ID('korenet_monitoring') IS NULL CREATE DATABASE korenet_monitoring;
GO
IF DB_ID('korenet_fx') IS NULL CREATE DATABASE korenet_fx;
GO
IF DB_ID('korenet_auth') IS NULL CREATE DATABASE korenet_auth;
GO
IF DB_ID('korenet_repair') IS NULL CREATE DATABASE korenet_repair;
GO
IF DB_ID('korenet_webhooks') IS NULL CREATE DATABASE korenet_webhooks;
GO
IF DB_ID('korenet_tenants') IS NULL CREATE DATABASE korenet_tenants;
GO
IF DB_ID('korenet_audit') IS NULL CREATE DATABASE korenet_audit;
GO
IF DB_ID('korenet_scheduler') IS NULL CREATE DATABASE korenet_scheduler;
GO
IF DB_ID('korenet_compliance_reports') IS NULL CREATE DATABASE korenet_compliance_reports;
GO
IF DB_ID('korenet_batch') IS NULL CREATE DATABASE korenet_batch;
GO
IF DB_ID('korenet_grpc') IS NULL CREATE DATABASE korenet_grpc;
GO
IF DB_ID('korenet_rate_limiter') IS NULL CREATE DATABASE korenet_rate_limiter;
GO
IF DB_ID('korenet_pipeline') IS NULL CREATE DATABASE korenet_pipeline;
GO
IF DB_ID('korenet_grpc_client') IS NULL CREATE DATABASE korenet_grpc_client;
GO
IF DB_ID('korenet_vault') IS NULL CREATE DATABASE korenet_vault;
GO
IF DB_ID('korenet_settlements') IS NULL CREATE DATABASE korenet_settlements;
GO
