-- KoreNet PostgreSQL initialization script
-- Creates per-module databases for local development

-- Fabric DB is created by POSTGRES_DB env var (korenet_fabric)

-- Per-module databases
CREATE DATABASE korenet_persistence;
CREATE DATABASE korenet_onboarding;
CREATE DATABASE korenet_topology;
CREATE DATABASE korenet_swift;
CREATE DATABASE korenet_monitoring;
CREATE DATABASE korenet_fx;
CREATE DATABASE korenet_auth;
CREATE DATABASE korenet_repair;

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE korenet_persistence TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_onboarding TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_topology TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_swift TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_monitoring TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_fx TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_auth TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_repair TO korenet;
