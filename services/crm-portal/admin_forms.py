"""KoreBank implementation draft catalogue for CRM administrators."""

import json

from flask import g, jsonify, session

from korenet_auth import require_role


HANDOFF = json.loads(r'''
{
  "project": {"name":"KoreBank 2.0 Unified Banking Ecosystem","version":"2.0.0","status":"Implementation Handoff","identityProvider":"KoreID","authentication":{"sso":true,"mfa":true,"passkeys":true,"deviceTrust":true}},
  "branding":{"preserveExistingColors":true,"preserveLogo":true,"replaceExistingPortalLayout":true,"mobileFirst":true,"responsive":true},
  "navigation":{"header":["Dashboard","Accounts","Payments","ETransfer","Cards","Payroll","Vault","Support","Profile"],"sidebarEnabled":true,"roleBasedVisibility":true},
  "roles":{
    "Employee":["Dashboard","Accounts","Payments","ETransfer","Cards","Payroll","Vault","Support","Profile"],
    "Manager":["Team","Approvals","Budgets"],
    "BusinessUser":["CorporateAccounts","MerchantBanking","Invoices","BusinessReporting"],
    "Treasury":["Treasury","Liquidity","Settlement","FX","Funding","EscrowManagement","NostroManagement","VostroManagement"],
    "Compliance":["AML","KYC","Audit","Monitoring"],
    "Administrator":["Users","Roles","Security","Integrations","System"]
  },
  "modules":{
    "Accounts":{"enabled":true,"features":["Checking","Savings","JointAccounts","Statements","Analytics","Beneficiaries","LinkedAccounts"]},
    "Payments":{"enabled":true,"features":["SendMoney","RequestMoney","InternalTransfers","WireTransfers","WiseTransfers","ApplePay","GooglePay","QRCodePayments"]},
    "ETransfer":{"enabled":true,"features":["EmailTransfer","SMSTransfer","KoreIDTransfer","AutoDeposit","RequestMoney","TransferHistory"]},
    "Cards":{"enabled":true,"features":["DebitCards","CreditCards","VirtualCards","FreezeCard","PINManagement","SpendingControls"]},
    "Payroll":{"enabled":true,"features":["Payslips","DirectDeposit","Benefits","TaxDocuments","PayrollHistory"]},
    "Vault":{"enabled":true,"features":["EmergencyFund","VacationFund","RetirementFund","EducationFund","HomeSavings","AutoSave","RoundUpSavings"]}
  },
  "universalTransferForms":{"enabled":true,"scope":"Entire KoreNet Ecosystem","channels":["KoreBank","KoreOne","Payroll","Treasury","Merchant","Corporate","CRM","NCD"],"supportedTransferTypes":["InternalTransfer","ETransfer","PayrollTransfer","CorporateTransfer","TreasuryTransfer","MerchantSettlement","WireTransfer","WiseTransfer","WalletTransfer"],"requiredFields":["SourceAccount","Destination","TransferType","Amount","Currency","Reference","ApprovalRouting"]},
  "settlementEngine":{"enabled":true,"settlementSources":["CustomerAccount","SettlementAccount","TreasuryAccount","EscrowAccount","InsuranceVault","ReserveVault","TreasuryVault","NostroAccount","VostroAccount"],"processingFlow":["Submitted","Validated","Approved","SettlementRequested","BankAcknowledged","Delivered","Reconciled","Completed"]},
  "escrowSystem":{"enabled":true,"features":["EscrowHold","EscrowRelease","EscrowSettlement","EscrowAudit","EscrowReconciliation"]},
  "insuranceVault":{"enabled":true,"selfSettlement":true,"coverageTypes":["SettlementFailure","DeliveryFailure","PayrollProtection","MerchantProtection","CorporateProtection"],"rulesEngine":true,"reimbursementTracking":true,"auditRequired":true},
  "nostro":{"enabled":true,"features":["CrossBorderSettlement","LiquidityManagement","CorrespondentBanking","MultiCurrencySettlement","ForeignExchangeSettlement"]},
  "vostro":{"enabled":true,"features":["InboundSettlement","PartnerBankSettlement","InterbankOperations","Reconciliation","AuditTracking"]},
  "forceSettlementIntegration":{"enabled":true,"integrateExistingPortal":true,"features":["ForceResettle","ForceResync","Reconcile","PACS028Tracking","BankAcknowledgementTracking","DeliveryFailureDetection","SettlementRecovery"]},
  "deliveryMonitoring":{"enabled":true,"dashboardWidgets":["PendingSettlements","FailedSettlements","FailedDeliveries","EscrowHolds","VaultCoverage","SettlementExceptions","NostroLiquidity","VostroReconciliation"]},
  "trackingTimeline":{"enabled":true,"stages":["Authenticated","Validated","Approved","Submitted","SettlementRequested","BankAcknowledged","Delivered","Reconciled","Completed","AuditRecorded"]},
  "operationsRecovery":{"enabled":true,"actions":["Resubmit","Resync","ForceReconcile","ForceSettlement","EscrowRelease","InsuranceSettlement","VaultSettlement","NostroRebalance","VostroReconcile"]},
  "security":{"framework":"Q.U.E.S.T","controls":["RBAC","ZeroTrust","MFA","Passkeys","ConditionalAccess","DeviceTrust","FraudMonitoring","ImmutableAuditTrail"]},
  "audit":{"enabled":true,"track":["Transfers","Settlements","EscrowActions","VaultActions","NostroMovements","VostroMovements","Approvals","Reconciliations"]},
  "eventBus":{"enabled":true,"events":["transfer.created","transfer.submitted","transfer.approved","transfer.rejected","transfer.delivered","transfer.completed","settlement.requested","settlement.acknowledged","settlement.reconciled","escrow.release.requested","escrow.release.completed","insurance.settlement.requested","insurance.settlement.completed","vault.settlement.requested","vault.settlement.completed","nostro.settlement.created","nostro.settlement.completed","vostro.reconciliation.started","vostro.reconciliation.completed"]},
  "deployment":{"replaceExistingUI":true,"retainBrandIdentity":true,"enableRBAC":true,"enableSettlementMonitoring":true,"enableEscrowSettlement":true,"enableInsuranceVaultSettlement":true,"enableNostroVostroSettlement":true,"enableUniversalTransferForms":true,"publishTarget":"Production","rollbackSupported":true}
}
''')


def admin_forms_visible():
  user = getattr(g, "_auth_user", None) or session.get("user") or {}
  return bool(set(user.get("roles", [])) & {"admin", "superadmin", "crm_admin"})


def register_admin_forms(app):
    @app.get("/api/admin-forms/korebank")
    @require_role("admin", "superadmin", "crm_admin")
    def korebank_admin_forms():
        response = jsonify({"mode": "draft", "configuration": HANDOFF})
        response.headers["Cache-Control"] = "no-store"
        return response