import React, { useEffect, useState } from 'react';
import {
  Box, Button, Card, CardContent, Chip, Grid, Table, TableBody,
  TableCell, TableContainer, TableHead, TableRow, Typography, Paper,
} from '@mui/material';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import apiClient from '../api/client';
import { Alert as AlertType, Project } from '../types';

const severityColors: Record<string, 'error' | 'warning' | 'info' | 'success'> = {
  critical: 'error', high: 'warning', medium: 'info', low: 'success',
};

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<AlertType[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProject, setSelectedProject] = useState<string>('');

  useEffect(() => {
    apiClient.get('/projects/').then(res => {
      setProjects(res.data);
      if (res.data.length > 0) setSelectedProject(res.data[0].id);
    });
  }, []);

  useEffect(() => {
    if (selectedProject) {
      apiClient.get(`/projects/${selectedProject}/alerts/`).then(res => setAlerts(res.data));
    }
  }, [selectedProject]);

  const handleResolve = async (alertId: string) => {
    try {
      await apiClient.put(`/projects/${selectedProject}/alerts/${alertId}/resolve`);
      apiClient.get(`/projects/${selectedProject}/alerts/`).then(res => setAlerts(res.data));
    } catch (err) {
      console.error(err);
    }
  };

  return (
    <Box>
      <Typography variant="h5" gutterBottom>Alerts</Typography>

      {projects.length > 0 && (
        <Box sx={{ mb: 2, display: 'flex', gap: 1 }}>
          {projects.map(p => (
            <Chip key={p.id} label={p.name} variant={selectedProject === p.id ? 'filled' : 'outlined'}
              color={selectedProject === p.id ? 'primary' : 'default'}
              onClick={() => setSelectedProject(p.id)} />
          ))}
        </Box>
      )}

      <Grid container spacing={2} sx={{ mb: 2 }}>
        <Grid item xs={3}>
          <Card><CardContent>
            <Typography variant="h4" color="error">{alerts.filter(a => a.severity === 'critical' && !a.resolved_at).length}</Typography>
            <Typography variant="body2">Critical</Typography>
          </CardContent></Card>
        </Grid>
        <Grid item xs={3}>
          <Card><CardContent>
            <Typography variant="h4" color="warning.main">{alerts.filter(a => a.severity === 'high' && !a.resolved_at).length}</Typography>
            <Typography variant="body2">High</Typography>
          </CardContent></Card>
        </Grid>
        <Grid item xs={3}>
          <Card><CardContent>
            <Typography variant="h4" color="info.main">{alerts.filter(a => !a.resolved_at).length}</Typography>
            <Typography variant="body2">Open</Typography>
          </CardContent></Card>
        </Grid>
        <Grid item xs={3}>
          <Card><CardContent>
            <Typography variant="h4" color="success.main">{alerts.filter(a => a.resolved_at).length}</Typography>
            <Typography variant="body2">Resolved</Typography>
          </CardContent></Card>
        </Grid>
      </Grid>

      <TableContainer component={Paper} sx={{ bgcolor: 'background.paper' }}>
        <Table>
          <TableHead>
            <TableRow>
              <TableCell>Severity</TableCell>
              <TableCell>Title</TableCell>
              <TableCell>Description</TableCell>
              <TableCell>Created</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>Actions</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {alerts.map((alert) => (
              <TableRow key={alert.id}>
                <TableCell><Chip label={alert.severity} color={severityColors[alert.severity] || 'default'} size="small" /></TableCell>
                <TableCell>{alert.title}</TableCell>
                <TableCell sx={{ maxWidth: 300 }}>{alert.body}</TableCell>
                <TableCell>{new Date(alert.created_at).toLocaleString()}</TableCell>
                <TableCell>{alert.resolved_at ? <Chip label="Resolved" color="success" size="small" /> : <Chip label="Open" color="warning" size="small" />}</TableCell>
                <TableCell>
                  {!alert.resolved_at && (
                    <Button size="small" startIcon={<CheckCircleIcon />} onClick={() => handleResolve(alert.id)}>Resolve</Button>
                  )}
                </TableCell>
              </TableRow>
            ))}
            {alerts.length === 0 && (
              <TableRow><TableCell colSpan={6} align="center">No alerts</TableCell></TableRow>
            )}
          </TableBody>
        </Table>
      </TableContainer>
    </Box>
  );
}
