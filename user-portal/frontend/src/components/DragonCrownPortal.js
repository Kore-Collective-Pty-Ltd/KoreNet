import React, { useMemo, useState } from 'react';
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
  const [loadingList, setLoadingList] = useState(false);
  const [requests, setRequests] = useState([]);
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

  return (
    <>
      <AppBar position="static">
        <Toolbar>
          <Typography variant="h6" component="div" sx={{ flexGrow: 1 }}>
            Dragon Crown Portal — dc.korenet.cloud
          </Typography>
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
            </Box>
          </Box>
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
