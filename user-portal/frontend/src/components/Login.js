import React, { useState } from 'react';
import {
  Container,
  Paper,
  TextField,
  Button,
  Typography,
  Box,
  Alert,
} from '@mui/material';
import axios from 'axios';
import { useMsal } from '@azure/msal-react';
import MicrosoftIcon from '@mui/icons-material/Microsoft';
import { loginRequest } from '../msalConfig';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'https://api.korenet.cloud';

function Login({ onLogin }) {
  const { instance } = useMsal();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [m365Loading, setM365Loading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const response = await axios.post(`${API_BASE_URL}/api/auth/login`, {
        email,
        password,
      });

      if (response.data.token) {
        onLogin(response.data.token);
      } else {
        setError('Invalid response from server');
      }
    } catch (err) {
      if (err.response) {
        setError(err.response.data?.message || 'Login failed. Please check your credentials.');
      } else if (err.request) {
        setError('Network error: Unable to reach the server. Please check your connection and try again.');
      } else {
        setError('An unexpected error occurred. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleMicrosoftSignIn = async () => {
    setError('');
    setM365Loading(true);

    try {
      const loginResponse = await instance.loginPopup(loginRequest);
      const idToken = loginResponse?.idToken;

      if (!idToken) {
        setError('Microsoft authentication did not return an id token');
        return;
      }

      const response = await axios.post(`${API_BASE_URL}/api/auth/m365`, {
        idToken,
      });

      if (response.data.token) {
        onLogin(response.data.token);
      } else {
        setError('Invalid response from server after Microsoft authentication');
      }
    } catch (err) {
      const popupErrorCode = err?.errorCode || err?.code || '';

      if (popupErrorCode && /popup|interaction/i.test(popupErrorCode)) {
        try {
          await instance.loginRedirect(loginRequest);
          return;
        } catch (redirectErr) {
          setError(redirectErr.response?.data?.message || redirectErr.message || 'Microsoft sign-in failed. Please try again.');
          return;
        }
      }

      if (err.response) {
        setError(err.response.data?.message || 'Microsoft sign-in failed.');
      } else if (err?.message) {
        setError(`Microsoft sign-in failed: ${err.message}`);
      } else {
        setError('Microsoft sign-in failed. Please try again.');
      }
    } finally {
      setM365Loading(false);
    }
  };

  return (
    <Container component="main" maxWidth="xs">
      <Box
        sx={{
          marginTop: 8,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
        }}
      >
        <Paper elevation={3} sx={{ padding: 4, width: '100%' }}>
          <Typography component="h1" variant="h5" align="center" gutterBottom>
            KoreNet Welcome Portal
          </Typography>
          <Typography variant="body2" align="center" color="textSecondary" gutterBottom>
            Access integration packages for South African banks
          </Typography>

          {error && (
            <Alert severity="error" sx={{ mt: 2 }}>
              {error}
            </Alert>
          )}

          <Box component="form" onSubmit={handleSubmit} sx={{ mt: 3 }}>
            <TextField
              margin="normal"
              required
              fullWidth
              id="email"
              label="Email Address"
              name="email"
              autoComplete="email"
              autoFocus
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
            <TextField
              margin="normal"
              required
              fullWidth
              name="password"
              label="Password"
              type="password"
              id="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <Button
              type="submit"
              fullWidth
              variant="contained"
              sx={{ mt: 3, mb: 2 }}
              disabled={loading}
            >
              {loading ? 'Signing In...' : 'Sign In'}
            </Button>
            <Button
              fullWidth
              variant="outlined"
              startIcon={<MicrosoftIcon />}
              sx={{ mb: 1 }}
              disabled={m365Loading}
              onClick={handleMicrosoftSignIn}
            >
              {m365Loading ? 'Connecting Microsoft 365...' : 'Sign In with Microsoft 365'}
            </Button>
          </Box>

          <Typography variant="body2" align="center" color="textSecondary" sx={{ mt: 2 }}>
            Version 7.7.7 | Kore Collective Pty Ltd
          </Typography>
        </Paper>
      </Box>
    </Container>
  );
}

export default Login;
