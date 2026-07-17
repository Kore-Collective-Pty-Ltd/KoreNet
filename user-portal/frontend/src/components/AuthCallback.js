import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Box, CircularProgress, Container, Paper, Typography, Alert } from '@mui/material';
import axios from 'axios';
import { useMsal } from '@azure/msal-react';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'https://api.korenet.cloud';

function AuthCallback({ onLogin }) {
  const { instance } = useMsal();
  const navigate = useNavigate();
  const [error, setError] = useState('');
  const [message, setMessage] = useState('Completing Microsoft sign-in...');

  useEffect(() => {
    let isMounted = true;

    const completeAuth = async () => {
      try {
        const result = await instance.handleRedirectPromise();

        if (!result?.idToken) {
          if (isMounted) {
            setError('Microsoft authentication did not return an id token.');
            setMessage('');
          }
          return;
        }

        const response = await axios.post(`${API_BASE_URL}/api/auth/m365`, {
          idToken: result.idToken,
        });

        if (!response.data.token) {
          throw new Error('Invalid response from server after Microsoft authentication');
        }

        onLogin(response.data.token);
        navigate('/dashboard', { replace: true });
      } catch (err) {
        if (!isMounted) {
          return;
        }

        setError(err.response?.data?.message || err.message || 'Microsoft sign-in failed. Please try again.');
        setMessage('');
      }
    };

    completeAuth();

    return () => {
      isMounted = false;
    };
  }, [instance, navigate, onLogin]);

  return (
    <Container component="main" maxWidth="sm">
      <Box
        sx={{
          minHeight: '100vh',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          py: 4,
        }}
      >
        <Paper elevation={4} sx={{ p: 4, width: '100%' }}>
          <Typography variant="h5" align="center" gutterBottom>
            Microsoft sign-in
          </Typography>

          {message && (
            <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
              <CircularProgress />
            </Box>
          )}

          {message && (
            <Typography variant="body2" align="center" color="textSecondary">
              {message}
            </Typography>
          )}

          {error && (
            <Alert severity="error" sx={{ mt: 2 }}>
              {error}
            </Alert>
          )}
        </Paper>
      </Box>
    </Container>
  );
}

export default AuthCallback;