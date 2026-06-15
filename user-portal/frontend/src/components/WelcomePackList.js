import React, { useState, useEffect } from 'react';
import {
  Container,
  Paper,
  Typography,
  Box,
  Button,
  AppBar,
  Toolbar,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Chip,
  Alert,
} from '@mui/material';
import { useNavigate, useLocation } from 'react-router-dom';
import DownloadIcon from '@mui/icons-material/Download';
import HomeIcon from '@mui/icons-material/Home';
import LogoutIcon from '@mui/icons-material/Logout';
import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'https://api.korenet.cloud';

function WelcomePackList({ user, onLogout }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [packs, setPacks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const welcomePacks = [
    {
      id: 'sarb',
      name: 'SARB',
      fullName: 'South African Reserve Bank',
      description: 'Regulatory compliance and settlement integration',
      version: '7.7.7',
      size: '2.5 MB',
      type: 'Regulatory',
    },
    {
      id: 'capitec',
      name: 'Capitec Bank',
      fullName: 'Capitec Bank Limited',
      description: 'Vault pairing, card issuance, and payment rails',
      version: '7.7.7',
      size: '3.1 MB',
      type: 'Commercial Bank',
    },
    {
      id: 'standard-bank',
      name: 'Standard Bank',
      fullName: 'Standard Bank Limited',
      description: 'Payment rails and settlement systems',
      version: '7.7.7',
      size: '2.8 MB',
      type: 'Commercial Bank',
    },
    {
      id: 'fnb',
      name: 'First National Bank',
      fullName: 'First National Bank Limited',
      description: 'Real-time payments and EFT integration',
      version: '7.7.7',
      size: '2.9 MB',
      type: 'Commercial Bank',
    },
    {
      id: 'nedbank',
      name: 'Nedbank',
      fullName: 'Nedbank Limited',
      description: 'Corporate banking and treasury integration',
      version: '7.7.7',
      size: '2.7 MB',
      type: 'Commercial Bank',
    },
    {
      id: 'absa',
      name: 'Absa Bank',
      fullName: 'Absa Bank Limited',
      description: 'Multi-currency settlement and SWIFT integration',
      version: '7.7.7',
      size: '3.0 MB',
      type: 'Commercial Bank',
    },
    {
      id: 'investec',
      name: 'Investec Bank',
      fullName: 'Investec Bank Limited',
      description: 'Treasury operations and nostro account management',
      version: '7.7.7',
      size: '2.6 MB',
      type: 'Investment Bank',
    },
  ];

  useEffect(() => {
    setPacks(welcomePacks);
    setLoading(false);
  }, []);

  const handleDownload = async (packId) => {
    try {
      const token = localStorage.getItem('korenet_token');
      const response = await axios.get(
        `${API_BASE_URL}/api/welcome-packs/${packId}/download`,
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
          responseType: 'blob',
        }
      );

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `korenet-${packId}-welcome-pack-v7.7.7.zip`);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (err) {
      setError(`Failed to download ${packId} pack: ${err.message}`);
    }
  };

  return (
    <>
      <AppBar position="static">
        <Toolbar>
          <Typography variant="h6" component="div" sx={{ flexGrow: 1 }}>
            Welcome Pack Library
          </Typography>
          <Button
            color="inherit"
            startIcon={<HomeIcon />}
            onClick={() => navigate('/dashboard')}
            sx={{ mr: 1 }}
          >
            Dashboard
          </Button>
          <Button
            color="inherit"
            startIcon={<LogoutIcon />}
            onClick={onLogout}
          >
            Logout
          </Button>
        </Toolbar>
      </AppBar>

      <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
        <Paper elevation={3} sx={{ p: 3, mb: 3 }}>
          <Typography variant="h4" gutterBottom>
            KoreNet Welcome Pack Library
          </Typography>
          <Typography variant="body1" color="textSecondary">
            Download comprehensive integration packages for South African banks. Each pack includes deployment scripts, configuration files, API documentation, and integration guides.
          </Typography>
        </Paper>

        {error && (
          <Alert severity="error" sx={{ mb: 3 }} onClose={() => setError('')}>
            {error}
          </Alert>
        )}

        <TableContainer component={Paper}>
          <Table>
            <TableHead>
              <TableRow>
                <TableCell><strong>Bank</strong></TableCell>
                <TableCell><strong>Description</strong></TableCell>
                <TableCell><strong>Type</strong></TableCell>
                <TableCell><strong>Version</strong></TableCell>
                <TableCell><strong>Size</strong></TableCell>
                <TableCell align="right"><strong>Actions</strong></TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {packs.map((pack) => (
                <TableRow key={pack.id} hover>
                  <TableCell>
                    <Typography variant="body1" fontWeight="bold">
                      {pack.name}
                    </Typography>
                    <Typography variant="caption" color="textSecondary">
                      {pack.fullName}
                    </Typography>
                  </TableCell>
                  <TableCell>{pack.description}</TableCell>
                  <TableCell>
                    <Chip 
                      label={pack.type} 
                      size="small" 
                      color={pack.type === 'Regulatory' ? 'primary' : 'default'}
                    />
                  </TableCell>
                  <TableCell>{pack.version}</TableCell>
                  <TableCell>{pack.size}</TableCell>
                  <TableCell align="right">
                    <Button
                      variant="contained"
                      size="small"
                      startIcon={<DownloadIcon />}
                      onClick={() => handleDownload(pack.id)}
                    >
                      Download
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>

        <Paper elevation={3} sx={{ p: 3, mt: 4 }}>
          <Typography variant="h6" gutterBottom>
            Package Contents
          </Typography>
          <Typography variant="body2" paragraph>
            Each welcome pack includes:
          </Typography>
          <ul>
            <li>README.md - Comprehensive integration guide</li>
            <li>config/ - Bank-specific configuration files</li>
            <li>scripts/ - Deployment and pairing scripts</li>
            <li>docs/ - API documentation and examples</li>
            <li>templates/ - Certificate and compliance templates</li>
          </ul>
        </Paper>
      </Container>
    </>
  );
}

export default WelcomePackList;
