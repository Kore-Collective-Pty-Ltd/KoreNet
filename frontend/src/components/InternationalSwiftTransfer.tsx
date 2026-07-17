import React, { useMemo, useState } from 'react';
import { api } from '../services/api';
import './InternationalSwiftTransfer.css';

interface User {
  email: string;
  username: string;
  token: string;
  isVIP: boolean;
  permissions: string[];
}

type RequestMode = 'treasury-nostro' | 'swift-payment';
type Step = 'details' | 'compliance' | 'review' | 'submitted';

interface RequestForm {
  requestMode: RequestMode;
  sourceType: 'CENTRAL_BANK_VAULT' | 'TREASURY';
  sourceName: string;
  sourceBic: string;
  sourceJurisdiction: string;
  localBankName: string;
  localBankBic: string;
  localBankNostro: string;
  beneficiaryName: string;
  beneficiaryAccount: string;
  beneficiaryBic: string;
  senderBic: string;
  receiverBic: string;
  amount: string;
  currency: string;
  purpose: string;
  reference: string;
  requestedExecutionDate: string;
  makerConfirmed: boolean;
}

interface ComplianceGate {
  id: string;
  label: string;
  status: 'pass' | 'fail' | 'warning';
  detail: string;
}

interface SubmittedRequest {
  requestId: string;
  auditId: string;
  createdAt: string;
  status: 'PENDING_APPROVAL';
  queue: 'TREASURY_OPERATIONS_REVIEW' | 'SWIFT_OPERATIONS_REVIEW';
  complianceSummary: string;
  payloadPreview: Record<string, string | boolean>;
}

interface ApprovalApiResponse {
  id: string;
  requestId: string;
  auditId: string;
  status: string;
  createdAt: string;
  requestMode: string;
  source: string;
  destinationBic: string;
  beneficiary: string;
  beneficiaryAccount: string;
  amount: string;
  currency: string;
  complianceSummary: string;
  blockers: string[];
  auditTrail: string[];
  payloadJson: string;
}

interface InternationalSwiftTransferProps {
  user: User;
}

const bicPattern = /^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$/;

const InternationalSwiftTransfer: React.FC<InternationalSwiftTransferProps> = ({ user }) => {
  const [form, setForm] = useState<RequestForm>({
    requestMode: 'treasury-nostro',
    sourceType: 'CENTRAL_BANK_VAULT',
    sourceName: '',
    sourceBic: '',
    sourceJurisdiction: 'ZA',
    localBankName: '',
    localBankBic: '',
    localBankNostro: '',
    beneficiaryName: '',
    beneficiaryAccount: '',
    beneficiaryBic: '',
    senderBic: '',
    receiverBic: '',
    amount: '',
    currency: 'USD',
    purpose: '',
    reference: '',
    requestedExecutionDate: new Date().toISOString().slice(0, 10),
    makerConfirmed: false,
  });

  const [step, setStep] = useState<Step>('details');
  const [error, setError] = useState('');
  const [submitted, setSubmitted] = useState<SubmittedRequest | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const currencies = ['USD', 'EUR', 'GBP', 'ZAR', 'AED', 'CHF', 'JPY', 'CAD', 'AUD', 'SGD'];

  const complianceGates = useMemo<ComplianceGate[]>(() => {
    const amount = Number(form.amount);
    const sourceBic = form.requestMode === 'treasury-nostro' ? form.sourceBic : form.senderBic;
    const receiverBic = form.requestMode === 'treasury-nostro' ? form.localBankBic : form.receiverBic;
    const hasMandatoryFields = Boolean(
      form.sourceName &&
      sourceBic &&
      receiverBic &&
      form.beneficiaryName &&
      form.beneficiaryAccount &&
      form.amount &&
      form.currency &&
      form.purpose
    );

    return [
      {
        id: 'mandatory-fields',
        label: 'Mandatory Settlement Data',
        status: hasMandatoryFields ? 'pass' : 'fail',
        detail: hasMandatoryFields ? 'Required fields are present.' : 'Beneficiary account, BICs, amount, and purpose are mandatory.',
      },
      {
        id: 'source-bic',
        label: 'Source BIC Format',
        status: bicPattern.test(sourceBic) ? 'pass' : 'fail',
        detail: bicPattern.test(sourceBic) ? 'Source BIC format is valid.' : 'Source BIC must be 8 or 11 alphanumeric characters.',
      },
      {
        id: 'receiver-bic',
        label: 'Destination BIC Format',
        status: bicPattern.test(receiverBic) ? 'pass' : 'fail',
        detail: bicPattern.test(receiverBic) ? 'Destination BIC format is valid.' : 'Destination BIC must be 8 or 11 alphanumeric characters.',
      },
      {
        id: 'beneficiary-account',
        label: 'Beneficiary Account Presence',
        status: form.beneficiaryAccount.trim() ? 'pass' : 'fail',
        detail: form.beneficiaryAccount.trim()
          ? 'Beneficiary account or IBAN captured.'
          : 'Requests to a BIC without a beneficiary account are blocked by policy.',
      },
      {
        id: 'amount',
        label: 'Amount Validation',
        status: amount > 0 ? 'pass' : 'fail',
        detail: amount > 0 ? 'Amount is positive.' : 'Amount must be greater than zero.',
      },
      {
        id: 'maker-checker',
        label: 'Maker Confirmation',
        status: form.makerConfirmed ? 'pass' : 'warning',
        detail: form.makerConfirmed
          ? 'Requester confirmed this is for approval routing only.'
          : 'Maker must confirm before the request can enter the approval queue.',
      },
      {
        id: 'sanctions',
        label: 'Sanctions / AML Review',
        status: 'warning',
        detail: 'Manual sanctions, AML, and source-of-funds review is still required by operations.',
      },
    ];
  }, [form]);

  const failedGates = complianceGates.filter(gate => gate.status === 'fail');
  const blockingWarnings = complianceGates.filter(gate => gate.id === 'maker-checker' && gate.status !== 'pass');

  const updateForm = <K extends keyof RequestForm>(key: K, value: RequestForm[K]) => {
    setForm(prev => ({ ...prev, [key]: value }));
  };

  const nextStep = async () => {
    if (step === 'details') {
      if (!form.sourceName || !form.amount || !form.purpose) {
        setError('Complete the request details before proceeding.');
        return;
      }
      setError('');
      setStep('compliance');
      return;
    }

    if (step === 'compliance') {
      if (failedGates.length > 0 || blockingWarnings.length > 0) {
        setError('Resolve all blocking validation issues before review.');
        return;
      }
      setError('');
      setStep('review');
      return;
    }

    if (step === 'review') {
      await submitRequest();
    }
  };

  const submitRequest = async () => {
    setIsSubmitting(true);
    const now = new Date();
    const requestId = `REQ-${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, '0')}${String(now.getDate()).padStart(2, '0')}-${Math.random().toString(36).slice(2, 8).toUpperCase()}`;
    const queue = form.requestMode === 'treasury-nostro' ? 'TREASURY_OPERATIONS_REVIEW' : 'SWIFT_OPERATIONS_REVIEW';
    const blockers = complianceGates.filter(gate => gate.status === 'fail').map(gate => gate.detail);
    const payloadPreview = {
      requestMode: form.requestMode,
      sourceName: form.sourceName,
      sourceBic: form.requestMode === 'treasury-nostro' ? form.sourceBic : form.senderBic,
      destinationBic: form.requestMode === 'treasury-nostro' ? form.localBankBic : form.receiverBic,
      beneficiaryName: form.beneficiaryName,
      beneficiaryAccount: form.beneficiaryAccount,
      amount: form.amount,
      currency: form.currency,
      purpose: form.purpose,
      makerConfirmed: form.makerConfirmed,
    };

    try {
      const response = await api.post<ApprovalApiResponse>(
        '/v1/approvals',
        {
          requestedBy: user.username,
          policyKey: 'treasury-swift-request',
          correlationId: requestId,
          payload: {
            requestId,
            requestMode: form.requestMode === 'treasury-nostro' ? 'Treasury to Nostro' : 'SWIFT Payment Request',
            sourceName: form.sourceName,
            destinationBic: form.requestMode === 'treasury-nostro' ? form.localBankBic : form.receiverBic,
            beneficiaryName: form.beneficiaryName,
            beneficiaryAccount: form.beneficiaryAccount,
            amount: form.amount,
            currency: form.currency,
            complianceSummary: `${complianceGates.filter(g => g.status === 'pass').length}/${complianceGates.length} gates passed; remaining warnings require manual approval review.`,
            blockers,
          },
        },
        user.token,
      );

      setSubmitted({
        requestId: response.requestId || requestId,
        auditId: response.auditId || '',
        createdAt: response.createdAt,
        status: 'PENDING_APPROVAL',
        queue,
        complianceSummary: response.complianceSummary,
        payloadPreview,
      });
      setError('');
      setStep('submitted');
    } catch (submissionError) {
      const message = submissionError instanceof Error ? submissionError.message : 'Unable to submit approval request.';
      setError(message);
    } finally {
      setIsSubmitting(false);
    }
  };

  const resetForm = () => {
    setForm({
      requestMode: 'treasury-nostro',
      sourceType: 'CENTRAL_BANK_VAULT',
      sourceName: '',
      sourceBic: '',
      sourceJurisdiction: 'ZA',
      localBankName: '',
      localBankBic: '',
      localBankNostro: '',
      beneficiaryName: '',
      beneficiaryAccount: '',
      beneficiaryBic: '',
      senderBic: '',
      receiverBic: '',
      amount: '',
      currency: 'USD',
      purpose: '',
      reference: '',
      requestedExecutionDate: new Date().toISOString().slice(0, 10),
      makerConfirmed: false,
    });
    setSubmitted(null);
    setStep('details');
    setError('');
  };

  const renderRequestDetails = () => (
    <div className="swift-form-section">
      <div className="swift-uip-banner safe-banner">
        Request intake only. No funds or SWIFT messages are transmitted from this screen.
      </div>

      <div className="swift-form-group">
        <h4>Request Mode</h4>
        <div className="swift-form-row">
          <div className="swift-field">
            <label>Workflow</label>
            <select title="Request workflow" value={form.requestMode} onChange={e => updateForm('requestMode', e.target.value as RequestMode)}>
              <option value="treasury-nostro">Central Bank Vault / Treasury to Nostro Request</option>
              <option value="swift-payment">SWIFT Payment Request</option>
            </select>
          </div>
          <div className="swift-field">
            <label>Requested Execution Date</label>
            <input title="Requested execution date" type="date" value={form.requestedExecutionDate} onChange={e => updateForm('requestedExecutionDate', e.target.value)} />
          </div>
        </div>
      </div>

      <div className="swift-form-group">
        <h4>Source Details</h4>
        <div className="swift-form-row">
          <div className="swift-field">
            <label>Source Type</label>
            <select title="Funding source type" value={form.sourceType} onChange={e => updateForm('sourceType', e.target.value as RequestForm['sourceType'])}>
              <option value="CENTRAL_BANK_VAULT">Central Bank Vault</option>
              <option value="TREASURY">Treasury</option>
            </select>
          </div>
          <div className="swift-field">
            <label>Source Name *</label>
            <input type="text" value={form.sourceName} onChange={e => updateForm('sourceName', e.target.value)} placeholder="Source vault or treasury name" />
          </div>
        </div>
        <div className="swift-form-row">
          <div className="swift-field">
            <label>{form.requestMode === 'treasury-nostro' ? 'Source BIC *' : 'Sender BIC *'}</label>
            <input
              type="text"
              value={form.requestMode === 'treasury-nostro' ? form.sourceBic : form.senderBic}
              onChange={e => updateForm(form.requestMode === 'treasury-nostro' ? 'sourceBic' : 'senderBic', e.target.value.toUpperCase())}
              placeholder="8 or 11 character BIC"
            />
          </div>
          <div className="swift-field">
            <label>Jurisdiction</label>
            <input type="text" value={form.sourceJurisdiction} onChange={e => updateForm('sourceJurisdiction', e.target.value.toUpperCase())} placeholder="ZA" maxLength={2} />
          </div>
        </div>
      </div>

      {form.requestMode === 'treasury-nostro' ? (
        <div className="swift-form-group">
          <h4>Nostro Routing</h4>
          <div className="swift-form-row">
            <div className="swift-field">
              <label>Local Bank Name *</label>
              <input type="text" value={form.localBankName} onChange={e => updateForm('localBankName', e.target.value)} placeholder="Receiving local bank" />
            </div>
            <div className="swift-field">
              <label>Local Bank BIC *</label>
              <input type="text" value={form.localBankBic} onChange={e => updateForm('localBankBic', e.target.value.toUpperCase())} placeholder="Receiving bank BIC" />
            </div>
          </div>
          <div className="swift-form-row">
            <div className="swift-field">
              <label>Nostro Account *</label>
              <input type="text" value={form.localBankNostro} onChange={e => updateForm('localBankNostro', e.target.value)} placeholder="Approved nostro account reference" />
            </div>
            <div className="swift-field">
              <label>Beneficiary Account / IBAN *</label>
              <input type="text" value={form.beneficiaryAccount} onChange={e => updateForm('beneficiaryAccount', e.target.value)} placeholder="Required for downstream credit" />
            </div>
          </div>
        </div>
      ) : (
        <div className="swift-form-group">
          <h4>SWIFT Routing</h4>
          <div className="swift-form-row">
            <div className="swift-field">
              <label>Receiver BIC *</label>
              <input type="text" value={form.receiverBic} onChange={e => updateForm('receiverBic', e.target.value.toUpperCase())} placeholder="Receiving institution BIC" />
            </div>
            <div className="swift-field">
              <label>Beneficiary BIC</label>
              <input type="text" value={form.beneficiaryBic} onChange={e => updateForm('beneficiaryBic', e.target.value.toUpperCase())} placeholder="Optional beneficiary bank BIC" />
            </div>
          </div>
          <div className="swift-form-row">
            <div className="swift-field">
              <label>Beneficiary Name *</label>
              <input type="text" value={form.beneficiaryName} onChange={e => updateForm('beneficiaryName', e.target.value)} placeholder="Legal beneficiary name" />
            </div>
            <div className="swift-field">
              <label>Beneficiary Account / IBAN *</label>
              <input type="text" value={form.beneficiaryAccount} onChange={e => updateForm('beneficiaryAccount', e.target.value)} placeholder="Mandatory for payment requests" />
            </div>
          </div>
        </div>
      )}

      <div className="swift-form-group">
        <h4>Beneficiary And Purpose</h4>
        <div className="swift-form-row">
          <div className="swift-field">
            <label>Beneficiary Name *</label>
            <input type="text" value={form.beneficiaryName} onChange={e => updateForm('beneficiaryName', e.target.value)} placeholder="Legal beneficiary name" />
          </div>
          <div className="swift-field">
            <label>Reference</label>
            <input type="text" value={form.reference} onChange={e => updateForm('reference', e.target.value)} placeholder="Instruction reference" />
          </div>
        </div>
        <div className="swift-form-row">
          <div className="swift-field">
            <label>Amount *</label>
            <input type="number" min="0" step="0.01" value={form.amount} onChange={e => updateForm('amount', e.target.value)} placeholder="0.00" />
          </div>
          <div className="swift-field">
            <label>Currency *</label>
            <select title="Requested currency" value={form.currency} onChange={e => updateForm('currency', e.target.value)}>
              {currencies.map(currency => (
                <option key={currency} value={currency}>{currency}</option>
              ))}
            </select>
          </div>
        </div>
        <div className="swift-form-row single-column">
          <div className="swift-field">
            <label>Purpose *</label>
            <input type="text" value={form.purpose} onChange={e => updateForm('purpose', e.target.value)} placeholder="Business purpose and authority basis" />
          </div>
        </div>
      </div>
    </div>
  );

  const renderCompliance = () => (
    <div className="swift-compliance-section">
      <h4>Compliance Gate Verification</h4>
      <p>The interface validates request completeness and policy blockers only. Operations still performs manual review.</p>
      <div className="swift-compliance-checks">
        {complianceGates.map(gate => (
          <div key={gate.id} className={`swift-check-item ${gate.status}`}>
            <span className="swift-check-icon">{gate.status === 'pass' ? 'PASS' : gate.status === 'fail' ? 'BLOCK' : 'REVIEW'}</span>
            <div>
              <div className="swift-check-label">{gate.label}</div>
              <div className="swift-check-detail">{gate.detail}</div>
            </div>
          </div>
        ))}
      </div>
      <div className="swift-ssi-confirm top-gap">
        <label className="swift-checkbox-label">
          <input type="checkbox" checked={form.makerConfirmed} onChange={e => updateForm('makerConfirmed', e.target.checked)} />
          I confirm this request is for approval routing only and does not authorize direct dispatch.
        </label>
      </div>
    </div>
  );

  const renderReview = () => (
    <div className="swift-confirm-section">
      <h4>Review Request Package</h4>
      <div className="swift-confirm-summary">
        <div className="swift-confirm-row"><span>Mode</span><strong>{form.requestMode === 'treasury-nostro' ? 'Treasury to Nostro' : 'SWIFT Payment Request'}</strong></div>
        <div className="swift-confirm-row"><span>Requester</span><strong>{user.username} ({user.email})</strong></div>
        <div className="swift-confirm-row"><span>Source</span><strong>{form.sourceType}: {form.sourceName}</strong></div>
        <div className="swift-confirm-row"><span>Destination BIC</span><strong>{form.requestMode === 'treasury-nostro' ? form.localBankBic : form.receiverBic}</strong></div>
        <div className="swift-confirm-row"><span>Beneficiary</span><strong>{form.beneficiaryName}</strong></div>
        <div className="swift-confirm-row"><span>Beneficiary Account</span><strong>{form.beneficiaryAccount}</strong></div>
        <div className="swift-confirm-row"><span>Amount</span><strong className="swift-confirm-amount">{form.amount} {form.currency}</strong></div>
        <div className="swift-confirm-row"><span>Purpose</span><strong>{form.purpose}</strong></div>
        <div className="swift-confirm-row highlight"><span>Approval Model</span><strong className="swift-uip-always">Maker / Checker Required</strong></div>
        <div className="swift-confirm-row highlight"><span>Dispatch Policy</span><strong className="swift-blocked">No direct dispatch from UI</strong></div>
      </div>
    </div>
  );

  const renderSubmitted = () => submitted && (
    <div className="swift-result-section">
      <div className="swift-result-header">
        <h4>Request Submitted For Approval</h4>
      </div>
      <div className="swift-result-details">
        <div className="swift-result-row"><span>Request ID</span><strong>{submitted.requestId}</strong></div>
        <div className="swift-result-row"><span>Audit ID</span><strong>{submitted.auditId}</strong></div>
        <div className="swift-result-row"><span>Status</span><strong className="swift-status-pending">{submitted.status}</strong></div>
        <div className="swift-result-row"><span>Approval Queue</span><strong>{submitted.queue}</strong></div>
        <div className="swift-result-row"><span>Created At</span><strong>{new Date(submitted.createdAt).toLocaleString()}</strong></div>
        <div className="swift-result-row"><span>Compliance Summary</span><strong>{submitted.complianceSummary}</strong></div>
      </div>
      <div className="swift-form-group top-gap">
        <h4>Payload Preview</h4>
        <pre className="swift-payload-preview">{JSON.stringify(submitted.payloadPreview, null, 2)}</pre>
      </div>
      <button className="swift-new-transfer-btn" onClick={resetForm}>Create Another Request</button>
    </div>
  );

  const stepLabels = ['Request Details', 'Compliance Gates', 'Review', 'Submitted'];
  const stepIndex = ['details', 'compliance', 'review', 'submitted'].indexOf(step);

  return (
    <div className="swift-transfer">
      <div className="swift-transfer-header">
        <h2>Treasury & SWIFT Request Intake</h2>
        <p>Safe request capture with compliance validation, maker-checker routing, and audit preview.</p>
      </div>

      <div className="swift-progress">
        {stepLabels.map((label, index) => (
          <div key={label} className={`swift-progress-step ${index <= stepIndex ? 'active' : ''} ${index < stepIndex ? 'completed' : ''}`}>
            <span className="swift-step-number">{index + 1}</span>
            <span className="swift-step-label">{label}</span>
          </div>
        ))}
      </div>

      {error && <div className="swift-error">{error}</div>}

      {step === 'details' && renderRequestDetails()}
      {step === 'compliance' && renderCompliance()}
      {step === 'review' && renderReview()}
      {step === 'submitted' && renderSubmitted()}

      {step !== 'submitted' && (
        <div className="swift-action-bar">
          {step !== 'details' && (
            <button className="swift-secondary-btn" onClick={() => setStep(step === 'review' ? 'compliance' : 'details')}>
              Back
            </button>
          )}
            <button className="swift-primary-btn" onClick={nextStep} disabled={isSubmitting}>
              {step === 'review' ? (isSubmitting ? 'Submitting...' : 'Submit For Approval') : 'Continue'}
          </button>
        </div>
      )}
    </div>
  );
};

export default InternationalSwiftTransfer;