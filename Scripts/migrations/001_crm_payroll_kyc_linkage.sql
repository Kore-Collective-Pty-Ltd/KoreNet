-- 001_crm_payroll_kyc_linkage.sql — KoreKYC ↔ payroll linkage columns.
-- Idempotent: safe to re-run. Binds each payroll employee to their KoreKYC
-- case, the verification timestamp, and their issued KoreOne card aggregate.
ALTER TABLE crm_payroll_employees
  ADD COLUMN IF NOT EXISTS kyc_case_id TEXT,
  ADD COLUMN IF NOT EXISTS kyc_verified_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS koreone_card_id TEXT;
CREATE INDEX IF NOT EXISTS crm_payroll_employees_kyc_case
  ON crm_payroll_employees (kyc_case_id) WHERE kyc_case_id IS NOT NULL;
