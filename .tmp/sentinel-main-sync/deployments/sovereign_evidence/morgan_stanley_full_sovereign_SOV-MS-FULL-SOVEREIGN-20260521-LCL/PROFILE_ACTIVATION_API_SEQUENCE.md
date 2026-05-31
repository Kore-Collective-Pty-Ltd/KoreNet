# MSNYUS33 profile activation API sequence

correlationId: `SOV-MS-FULL-SOVEREIGN-20260521-LCL`

1. POST /api/tenants/provision - applicationId `BANK-ONBOARD-MSNYUS33`, bankSlug `morgan-stanley`
2. POST /api/tenants/{tenantId}/activate - JWT + LICK headers
3. POST /api/onboard - internetBanking, treasuryManagement, openBankingApi
4. POST /api/vault/store-deployment-config - deploymentId `sov-morgan-stanley`
5. POST /api/vault/setup-with-deployment-config
6. POST /api/v1/sovereign/emergency-payroll/integration/MSNYUS33/signoff-batch
7. GET /api/v1/sovereign/signoff/MSNYUS33 - verify satisfiedGates=8
