import React, { useEffect, useMemo, useState } from 'react';
import {
  Container,
  Paper,
  Typography,
  Box,
  Button,
  AppBar,
  Toolbar,
  TextField,
  MenuItem,
  Alert,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Chip,
  Divider,
} from '@mui/material';
import { useNavigate } from 'react-router-dom';
import HomeIcon from '@mui/icons-material/Home';
import LogoutIcon from '@mui/icons-material/Logout';
import SendIcon from '@mui/icons-material/Send';
import RefreshIcon from '@mui/icons-material/Refresh';
import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'https://api.korenet.cloud';

const NETWORK_OPTIONS = ['TRC20', 'ERC20', 'BEP20'];

function DragonCrownPortal({ user, onLogout }) {
  const navigate = useNavigate();
  const [amountUsdt, setAmountUsdt] = useState('');
  const [destinationAddress, setDestinationAddress] = useState('');
  const [network, setNetwork] = useState('TRC20');
  const [approvalReference, setApprovalReference] = useState('');
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submittingApplication, setSubmittingApplication] = useState(false);
  const [loadingList, setLoadingList] = useState(false);
  const [loadingApplications, setLoadingApplications] = useState(false);
  const [loadingMonitoring, setLoadingMonitoring] = useState(false);
  const [requests, setRequests] = useState([]);
  const [applications, setApplications] = useState([]);
  const [monitoring, setMonitoring] = useState(null);
  const [escalations, setEscalations] = useState([]);
  const [applicationType, setApplicationType] = useState('Grant');
  const [institution, setInstitution] = useState('');
  const [requestedAmountUsdt, setRequestedAmountUsdt] = useState('');
  const [applicationNote, setApplicationNote] = useState('');
  const [escalationReferenceType, setEscalationReferenceType] = useState('withdrawal');
  const [escalationReferenceId, setEscalationReferenceId] = useState('');
  const [escalationSeverity, setEscalationSeverity] = useState('L1');
  const [escalationReason, setEscalationReason] = useState('');
  const [submittingEscalation, setSubmittingEscalation] = useState(false);
  const [loadingEscalations, setLoadingEscalations] = useState(false);
  const [loadingOmegaProfile, setLoadingOmegaProfile] = useState(false);
  const [omegaProfile, setOmegaProfile] = useState(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const authHeaders = useMemo(() => {
    const token = localStorage.getItem('korenet_token');
    return {
      Authorization: `Bearer ${token}`,
    };
  }, []);

  const loadMyRequests = async () => {
    setLoadingList(true);
    setError('');
    try {
      const response = await axios.get(`${API_BASE_URL}/api/dragon-crown/withdrawals/mine`, {
        headers: authHeaders,
      });
      setRequests(response.data.requests || []);
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load withdrawal requests');
    } finally {
      setLoadingList(false);
    }
  };

  const loadMyApplications = async () => {
    setLoadingApplications(true);
    setError('');
    try {
      const response = await axios.get(`${API_BASE_URL}/api/dragon-crown/applications/mine`, {
        headers: authHeaders,
      });
      setApplications(response.data.applications || []);
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load applications');
    } finally {
      setLoadingApplications(false);
    }
  };

  const loadMonitoring = async () => {
    if (user.role !== 'superadmin') {
      return;
    }

    setLoadingMonitoring(true);
    setError('');
    try {
      const response = await axios.get(`${API_BASE_URL}/api/dragon-crown/monitoring`, {
        headers: authHeaders,
      });
      setMonitoring(response.data);
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load monitoring data');
    } finally {
      setLoadingMonitoring(false);
    }
  };

  const loadMyEscalations = async () => {
    setLoadingEscalations(true);
    setError('');
    try {
      const response = await axios.get(`${API_BASE_URL}/api/dragon-crown/escalations/mine`, {
        headers: authHeaders,
      });
      setEscalations(response.data.escalations || []);
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load escalations');
    } finally {
      setLoadingEscalations(false);
    }
  };

  const loadOmegaUltraProfile = async () => {
    setLoadingOmegaProfile(true);
    setError('');
    try {
      const response = await axios.get(`${API_BASE_URL}/api/dragon-crown/omega-ultra-profile`, {
        headers: authHeaders,
      });
      setOmegaProfile(response.data?.profile || null);
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load Omega Ultra profile');
    } finally {
      setLoadingOmegaProfile(false);
    }
  };

  useEffect(() => {
    loadMyRequests();
    loadMyApplications();
    loadMyEscalations();
    loadOmegaUltraProfile();
  }, []);

  const handleApplicationSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setSuccess('');

    if (!institution || !institution.trim()) {
      setError('Please provide an institution for the application');
      return;
    }

    if (!requestedAmountUsdt || Number(requestedAmountUsdt) <= 0) {
      setError('Please provide a valid requested USDT amount for the application');
      return;
    }

    setSubmittingApplication(true);
    try {
      const payload = {
        applicationType,
        institution: institution.trim(),
        requestedAmountUsdt: Number(requestedAmountUsdt),
        note: applicationNote.trim(),
      };

      const response = await axios.post(`${API_BASE_URL}/api/dragon-crown/applications`, payload, {
        headers: authHeaders,
      });

      const applicationId = response.data?.application?.applicationId;
      setSuccess(`Application submitted successfully${applicationId ? ` (${applicationId})` : ''}.`);
      setInstitution('');
      setRequestedAmountUsdt('');
      setApplicationNote('');
      await loadMyApplications();
      await loadMonitoring();
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to submit application');
    } finally {
      setSubmittingApplication(false);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setSuccess('');

    if (!amountUsdt || Number(amountUsdt) <= 0) {
      setError('Please provide a valid USDT amount');
      return;
    }

    if (!destinationAddress || destinationAddress.trim().length < 10) {
      setError('Please provide a valid destination wallet address');
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        amountUsdt: Number(amountUsdt),
        destinationAddress: destinationAddress.trim(),
        network,
        approvalReference: approvalReference.trim(),
        note: note.trim(),
      };

      const response = await axios.post(`${API_BASE_URL}/api/dragon-crown/withdrawals`, payload, {
        headers: authHeaders,
      });

      const requestId = response.data?.request?.requestId;
      setSuccess(`Withdrawal request submitted successfully${requestId ? ` (${requestId})` : ''}.`);
      setAmountUsdt('');
      setDestinationAddress('');
      setApprovalReference('');
      setNote('');
      await loadMyRequests();
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to submit request');
    } finally {
      setSubmitting(false);
    }
  };

  const handleEscalationSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setSuccess('');

    const normalizedReferenceType = escalationReferenceType.trim().toLowerCase();
    const normalizedReferenceId = escalationReferenceId.trim();
    const normalizedReason = escalationReason.trim();

    if (!normalizedReason) {
      setError('Please provide an escalation reason');
      return;
    }

    if (normalizedReferenceType !== 'general' && !normalizedReferenceId) {
      setError('Please provide a related reference ID for application/withdrawal escalation');
      return;
    }

    setSubmittingEscalation(true);
    try {
      const payload = {
        referenceType: normalizedReferenceType,
        referenceId: normalizedReferenceId,
        severity: escalationSeverity,
        reason: normalizedReason,
      };

      const response = await axios.post(`${API_BASE_URL}/api/dragon-crown/escalations`, payload, {
        headers: authHeaders,
      });

      const escalationId = response.data?.escalation?.escalationId;
      setSuccess(`Escalation submitted successfully${escalationId ? ` (${escalationId})` : ''}.`);
      setEscalationReferenceId('');
      setEscalationSeverity('L1');
      setEscalationReason('');
      await loadMyEscalations();
      await loadMonitoring();
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to submit escalation');
    } finally {
      setSubmittingEscalation(false);
    }
  };

  return (
    <>
      <AppBar position="static">
        <Toolbar>
          <Typography variant="h6" component="div" sx={{ flexGrow: 1 }}>
            Dragon Crown Portal — dc.korenet.cloud
          </Typography>
          <Chip
            label={`OMEGA ULTRA • ${(omegaProfile?.variant || 'omega_ultra_prime_infinity').toUpperCase()}`}
            size="small"
            sx={{
              mr: 2,
              color: '#fff',
              background: 'linear-gradient(135deg,#6a11cb,#2575fc)',
              fontWeight: 700,
            }}
          />
          <Typography variant="body2" sx={{ mr: 2 }}>
            {user.email}
          </Typography>
          <Button color="inherit" startIcon={<HomeIcon />} onClick={() => navigate('/dashboard')} sx={{ mr: 1 }}>
            Dashboard
          </Button>
          <Button color="inherit" startIcon={<LogoutIcon />} onClick={onLogout}>
            Logout
          </Button>
        </Toolbar>
      </AppBar>

      <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
        <Paper elevation={3} sx={{ p: 3, mb: 3 }}>
          <Typography variant="h4" gutterBottom>
            USDT Withdrawal Request Submission
          </Typography>
          <Typography variant="body2" color="textSecondary">
            Sovereign-safe mode: this portal submits and tracks withdrawal requests only. It does not execute payments or settlements.
          </Typography>
        </Paper>

        {error && (
          <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError('')}>
            {error}
          </Alert>
        )}

        {success && (
          <Alert severity="success" sx={{ mb: 2 }} onClose={() => setSuccess('')}>
            {success}
          </Alert>
        )}

        <Paper elevation={3} sx={{ p: 3, mb: 3 }}>
          <Typography variant="h6" gutterBottom>
            Submit Approved Withdrawal
          </Typography>
          <Box component="form" onSubmit={handleSubmit} sx={{ display: 'grid', gap: 2 }}>
            <TextField
              required
              label="USDT Amount"
              type="number"
              value={amountUsdt}
              onChange={(e) => setAmountUsdt(e.target.value)}
              inputProps={{ min: 0, step: '0.000001' }}
            />
            <TextField
              required
              label="Destination Wallet Address"
              value={destinationAddress}
              onChange={(e) => setDestinationAddress(e.target.value)}
            />
            <TextField
              select
              required
              label="Network"
              value={network}
              onChange={(e) => setNetwork(e.target.value)}
            >
              {NETWORK_OPTIONS.map((option) => (
                <MenuItem key={option} value={option}>
                  {option}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              label="Approval Reference"
              placeholder="APP-..."
              value={approvalReference}
              onChange={(e) => setApprovalReference(e.target.value)}
              helperText="Use your approved reference. APP-* refs are marked as ready for runbook."
            />
            <TextField
              label="Request Note"
              multiline
              minRows={2}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />

            <Box sx={{ display: 'flex', gap: 2 }}>
              <Button type="submit" variant="contained" startIcon={<SendIcon />} disabled={submitting}>
                {submitting ? 'Submitting...' : 'Submit Withdrawal Request'}
              </Button>
              <Button variant="outlined" startIcon={<RefreshIcon />} onClick={loadMyRequests} disabled={loadingList}>
                {loadingList ? 'Refreshing...' : 'Refresh My Requests'}
              </Button>
              <Button variant="outlined" startIcon={<RefreshIcon />} onClick={loadMyApplications} disabled={loadingApplications}>
                {loadingApplications ? 'Refreshing...' : 'Refresh My Applications'}
              </Button>
              <Button variant="outlined" startIcon={<RefreshIcon />} onClick={loadMyEscalations} disabled={loadingEscalations}>
                {loadingEscalations ? 'Refreshing...' : 'Refresh My Escalations'}
              </Button>
              <Button variant="outlined" startIcon={<RefreshIcon />} onClick={loadOmegaUltraProfile} disabled={loadingOmegaProfile}>
                {loadingOmegaProfile ? 'Refreshing...' : 'Refresh Omega Ultra'}
              </Button>
              {user.role === 'superadmin' && (
                <Button variant="outlined" startIcon={<RefreshIcon />} onClick={loadMonitoring} disabled={loadingMonitoring}>
                  {loadingMonitoring ? 'Refreshing...' : 'Refresh Monitoring'}
                </Button>
              )}
            </Box>
          </Box>
        </Paper>

        <Paper elevation={3} sx={{ p: 3, mb: 3 }}>
          <Typography variant="h6" gutterBottom>
            Omega Ultra Component Profile
          </Typography>
          {!omegaProfile ? (
            <Typography variant="body2" color="textSecondary">
              Profile not loaded yet.
            </Typography>
          ) : (
            <>
              <Typography variant="body2">Mode: {omegaProfile.mode}</Typography>
              <Typography variant="body2">Variant: {omegaProfile.variant}</Typography>
              <Typography variant="body2">Sovereign: {omegaProfile.sovereign ? 'true' : 'false'}</Typography>
              <Typography variant="body2" sx={{ mt: 1 }}>
                Capabilities: {(omegaProfile.capabilities || []).join(', ')}
              </Typography>
            </>
          )}
        </Paper>

        <Paper elevation={3} sx={{ p: 3, mb: 3 }}>
          <Typography variant="h6" gutterBottom>
            Submit Dragon Crown Application
          </Typography>
          <Box component="form" onSubmit={handleApplicationSubmit} sx={{ display: 'grid', gap: 2 }}>
            <TextField
              select
              required
              label="Application Type"
              value={applicationType}
              onChange={(e) => setApplicationType(e.target.value)}
            >
              {['Grant', 'Withdrawal Authorization', 'Institution Onboarding'].map((option) => (
                <MenuItem key={option} value={option}>
                  {option}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              required
              label="Institution"
              value={institution}
              onChange={(e) => setInstitution(e.target.value)}
            />
            <TextField
              required
              label="Requested Amount (USDT)"
              type="number"
              value={requestedAmountUsdt}
              onChange={(e) => setRequestedAmountUsdt(e.target.value)}
              inputProps={{ min: 0, step: '0.000001' }}
            />
            <TextField
              label="Application Note"
              multiline
              minRows={2}
              value={applicationNote}
              onChange={(e) => setApplicationNote(e.target.value)}
            />
            <Box>
              <Button type="submit" variant="contained" startIcon={<SendIcon />} disabled={submittingApplication}>
                {submittingApplication ? 'Submitting...' : 'Submit Application'}
              </Button>
            </Box>
          </Box>
        </Paper>

        <Paper elevation={3} sx={{ p: 3, mb: 3 }}>
          <Typography variant="h6" gutterBottom>
            Submit Escalation
          </Typography>
          <Box component="form" onSubmit={handleEscalationSubmit} sx={{ display: 'grid', gap: 2 }}>
            <TextField
              select
              required
              label="Reference Type"
              value={escalationReferenceType}
              onChange={(e) => setEscalationReferenceType(e.target.value)}
            >
              {[
                { value: 'withdrawal', label: 'Withdrawal' },
                { value: 'application', label: 'Application' },
                { value: 'general', label: 'General' },
              ].map((option) => (
                <MenuItem key={option.value} value={option.value}>
                  {option.label}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              label="Reference ID"
              placeholder="DCW-... or DCA-..."
              value={escalationReferenceId}
              onChange={(e) => setEscalationReferenceId(e.target.value)}
              helperText={escalationReferenceType === 'general' ? 'Optional for general escalations' : 'Required for application/withdrawal escalations'}
            />
            <TextField
              select
              required
              label="Severity"
              value={escalationSeverity}
              onChange={(e) => setEscalationSeverity(e.target.value)}
            >
              {['L1', 'L2', 'L3', 'L4'].map((level) => (
                <MenuItem key={level} value={level}>
                  {level}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              required
              label="Escalation Reason"
              multiline
              minRows={2}
              value={escalationReason}
              onChange={(e) => setEscalationReason(e.target.value)}
            />
            <Box>
              <Button type="submit" variant="contained" startIcon={<SendIcon />} disabled={submittingEscalation}>
                {submittingEscalation ? 'Submitting...' : 'Submit Escalation'}
              </Button>
            </Box>
          </Box>
        </Paper>

        <Paper elevation={3} sx={{ p: 3, mb: 3 }}>
          <Typography variant="h6" gutterBottom>
            My Applications
          </Typography>
          <TableContainer>
            <Table>
              <TableHead>
                <TableRow>
                  <TableCell><strong>Application ID</strong></TableCell>
                  <TableCell><strong>Type</strong></TableCell>
                  <TableCell><strong>Institution</strong></TableCell>
                  <TableCell><strong>Amount (USDT)</strong></TableCell>
                  <TableCell><strong>Status</strong></TableCell>
                  <TableCell><strong>Created (UTC)</strong></TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {applications.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={6} align="center">
                      No applications yet.
                    </TableCell>
                  </TableRow>
                ) : (
                  applications.map((application) => (
                    <TableRow key={application.applicationId} hover>
                      <TableCell>{application.applicationId}</TableCell>
                      <TableCell>{application.applicationType}</TableCell>
                      <TableCell>{application.institution}</TableCell>
                      <TableCell>{application.requestedAmountUsdt}</TableCell>
                      <TableCell>
                        <Chip label={application.status} size="small" color="default" />
                      </TableCell>
                      <TableCell>{application.createdAtUtc}</TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </TableContainer>
        </Paper>

        {user.role === 'superadmin' && (
          <Paper elevation={3} sx={{ p: 3, mb: 3 }}>
            <Typography variant="h6" gutterBottom>
              Superadmin Monitoring
            </Typography>
            {!monitoring ? (
              <Typography variant="body2" color="textSecondary">
                Monitoring data not loaded yet. Click “Refresh Monitoring”.
              </Typography>
            ) : (
              <>
                <Typography variant="body2" color="textSecondary">
                  Generated at (UTC): {monitoring.generatedAtUtc}
                </Typography>
                <Divider sx={{ my: 2 }} />
                <Typography variant="subtitle1">Applications</Typography>
                <Typography variant="body2">Total: {monitoring.monitoring?.applications?.total ?? 0}</Typography>
                <Typography variant="body2" sx={{ mb: 2 }}>
                  By Status: {JSON.stringify(monitoring.monitoring?.applications?.byStatus || {})}
                </Typography>
                <Typography variant="subtitle1">Withdrawal Requests</Typography>
                <Typography variant="body2">Total: {monitoring.monitoring?.withdrawalRequests?.total ?? 0}</Typography>
                <Typography variant="body2">
                  By Status: {JSON.stringify(monitoring.monitoring?.withdrawalRequests?.byStatus || {})}
                </Typography>
                <Typography variant="subtitle1" sx={{ mt: 2 }}>Escalations</Typography>
                <Typography variant="body2">Total: {monitoring.monitoring?.escalations?.total ?? 0}</Typography>
                <Typography variant="body2">
                  By Status: {JSON.stringify(monitoring.monitoring?.escalations?.byStatus || {})}
                </Typography>
              </>
            )}
          </Paper>
        )}

        <Paper elevation={3} sx={{ p: 3, mb: 3 }}>
          <Typography variant="h6" gutterBottom>
            My Escalations
          </Typography>
          <TableContainer>
            <Table>
              <TableHead>
                <TableRow>
                  <TableCell><strong>Escalation ID</strong></TableCell>
                  <TableCell><strong>Reference</strong></TableCell>
                  <TableCell><strong>Severity</strong></TableCell>
                  <TableCell><strong>Status</strong></TableCell>
                  <TableCell><strong>Created (UTC)</strong></TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {escalations.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={5} align="center">
                      No escalations yet.
                    </TableCell>
                  </TableRow>
                ) : (
                  escalations.map((escalation) => (
                    <TableRow key={escalation.escalationId} hover>
                      <TableCell>{escalation.escalationId}</TableCell>
                      <TableCell>{escalation.referenceType}{escalation.referenceId ? ` (${escalation.referenceId})` : ''}</TableCell>
                      <TableCell>{escalation.severity}</TableCell>
                      <TableCell>
                        <Chip label={escalation.status} size="small" color="default" />
                      </TableCell>
                      <TableCell>{escalation.createdAtUtc}</TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </TableContainer>
        </Paper>

        <Paper elevation={3} sx={{ p: 3 }}>
          <Typography variant="h6" gutterBottom>
            My Withdrawal Requests
          </Typography>
          <TableContainer>
            <Table>
              <TableHead>
                <TableRow>
                  <TableCell><strong>Request ID</strong></TableCell>
                  <TableCell><strong>Amount (USDT)</strong></TableCell>
                  <TableCell><strong>Network</strong></TableCell>
                  <TableCell><strong>Approval Ref</strong></TableCell>
                  <TableCell><strong>Status</strong></TableCell>
                  <TableCell><strong>Created (UTC)</strong></TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {requests.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={6} align="center">
                      No requests yet. Submit your first approved withdrawal request.
                    </TableCell>
                  </TableRow>
                ) : (
                  requests.map((request) => (
                    <TableRow key={request.requestId} hover>
                      <TableCell>{request.requestId}</TableCell>
                      <TableCell>{request.amountUsdt}</TableCell>
                      <TableCell>{request.network}</TableCell>
                      <TableCell>{request.approvalReference || '—'}</TableCell>
                      <TableCell>
                        <Chip
                          label={request.status}
                          size="small"
                          color={request.status === 'approved_ready_for_runbook' ? 'success' : 'default'}
                        />
                      </TableCell>
                      <TableCell>{request.createdAtUtc}</TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </TableContainer>
        </Paper>
      </Container>
    </>
  );
}

export default DragonCrownPortal;
