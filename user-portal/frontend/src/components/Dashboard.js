import React from 'react';
import {
  Container,
  Paper,
  Typography,
  Box,
  Button,
  Grid,
  Card,
  CardContent,
  CardActions,
  AppBar,
  Toolbar,
} from '@mui/material';
import { useNavigate } from 'react-router-dom';
import AccountBalanceIcon from '@mui/icons-material/AccountBalance';
import DescriptionIcon from '@mui/icons-material/Description';
import AdminPanelSettingsIcon from '@mui/icons-material/AdminPanelSettings';
import LogoutIcon from '@mui/icons-material/Logout';
import ShieldIcon from '@mui/icons-material/Shield';

function Dashboard({ user, onLogout }) {
  const navigate = useNavigate();

  const banks = [
    { id: 'sarb', name: 'SARB', description: 'South African Reserve Bank regulatory integration' },
    { id: 'capitec', name: 'Capitec Bank', description: 'Vault pairing and card issuance' },
    { id: 'standard-bank', name: 'Standard Bank', description: 'Payment rails and settlement' },
    { id: 'fnb', name: 'First National Bank', description: 'Real-time payments integration' },
    { id: 'nedbank', name: 'Nedbank', description: 'Corporate banking integration' },
    { id: 'absa', name: 'Absa Bank', description: 'Multi-currency settlement' },
    { id: 'investec', name: 'Investec Bank', description: 'Treasury and nostro accounts' },
  ];

  return (
    <>
      <AppBar position="static">
        <Toolbar>
          <AccountBalanceIcon sx={{ mr: 2 }} />
          <Typography variant="h6" component="div" sx={{ flexGrow: 1 }}>
            KoreNet Welcome Portal
          </Typography>
          <Typography variant="body1" sx={{ mr: 2 }}>
            {user.email}
          </Typography>
          {user.role === 'superadmin' && (
            <Button
              color="inherit"
              startIcon={<AdminPanelSettingsIcon />}
              onClick={() => navigate('/admin')}
              sx={{ mr: 1 }}
            >
              Admin
            </Button>
          )}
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
            Welcome to KoreNet Integration Portal
          </Typography>
          <Typography variant="body1" color="textSecondary">
            Access comprehensive integration packages for South African banks and SARB regulatory compliance.
          </Typography>
        </Paper>

        <Typography variant="h5" gutterBottom sx={{ mt: 4, mb: 2 }}>
          Available Welcome Packs
        </Typography>

        <Grid container spacing={3}>
          {banks.map((bank) => (
            <Grid item xs={12} sm={6} md={4} key={bank.id}>
              <Card>
                <CardContent>
                  <Typography variant="h6" gutterBottom>
                    {bank.name}
                  </Typography>
                  <Typography variant="body2" color="textSecondary">
                    {bank.description}
                  </Typography>
                </CardContent>
                <CardActions>
                  <Button
                    size="small"
                    startIcon={<DescriptionIcon />}
                    onClick={() => navigate('/welcome-packs', { state: { bankId: bank.id } })}
                  >
                    View Pack
                  </Button>
                </CardActions>
              </Card>
            </Grid>
          ))}
        </Grid>

        <Paper elevation={3} sx={{ p: 3, mt: 4 }}>
          <Typography variant="h6" gutterBottom>
            Quick Links
          </Typography>
          <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
            <Button variant="outlined" onClick={() => navigate('/welcome-packs')}>
              Browse All Packs
            </Button>
            <Button variant="outlined" startIcon={<ShieldIcon />} onClick={() => navigate('/dragon-crown')}>
              Dragon Crown Portal
            </Button>
            <Button variant="outlined" href="https://docs.korenet.cloud" target="_blank">
              Documentation
            </Button>
            <Button variant="outlined" href="https://api.korenet.cloud" target="_blank">
              API Reference
            </Button>
          </Box>
        </Paper>
      </Container>
    </>
  );
}

export default Dashboard;
