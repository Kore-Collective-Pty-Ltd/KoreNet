import React, { useEffect, useState } from 'react';
import {
  Box, Card, CardContent, Chip, CircularProgress, Grid, Table, TableBody,
  TableCell, TableContainer, TableHead, TableRow, Typography, Paper,
} from '@mui/material';
import apiClient from '../api/client';
import { Run } from '../types';

const statusColors: Record<string, 'default' | 'primary' | 'success' | 'error' | 'warning'> = {
  pending: 'warning',
  running: 'primary',
  completed: 'success',
  failed: 'error',
  cancelled: 'default',
};

export default function RunsPage() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedRun, setSelectedRun] = useState<any>(null);

  useEffect(() => {
    apiClient.get('/runs/').then(res => { setRuns(res.data); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  const handleViewRun = async (runId: string) => {
    try {
      const res = await apiClient.get(`/runs/${runId}`);
      setSelectedRun(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  if (loading) return <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}><CircularProgress /></Box>;

  return (
    <Box>
      <Typography variant="h5" gutterBottom>Runs</Typography>

      <TableContainer component={Paper} sx={{ bgcolor: 'background.paper', mb: 3 }}>
        <Table>
          <TableHead>
            <TableRow>
              <TableCell>Run ID</TableCell>
              <TableCell>Scenario</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>Started</TableCell>
              <TableCell>Ended</TableCell>
              <TableCell>Actions</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {runs.map((run) => (
              <TableRow key={run.id} hover sx={{ cursor: 'pointer' }} onClick={() => handleViewRun(run.id)}>
                <TableCell>{run.id.slice(0, 8)}...</TableCell>
                <TableCell>{run.scenario_id.slice(0, 8)}...</TableCell>
                <TableCell><Chip label={run.status} color={statusColors[run.status] || 'default'} size="small" /></TableCell>
                <TableCell>{run.started_at ? new Date(run.started_at).toLocaleString() : '-'}</TableCell>
                <TableCell>{run.ended_at ? new Date(run.ended_at).toLocaleString() : '-'}</TableCell>
                <TableCell><Chip label="View" size="small" variant="outlined" onClick={() => handleViewRun(run.id)} /></TableCell>
              </TableRow>
            ))}
            {runs.length === 0 && (
              <TableRow><TableCell colSpan={6} align="center">No runs yet</TableCell></TableRow>
            )}
          </TableBody>
        </Table>
      </TableContainer>

      {selectedRun && (
        <Card>
          <CardContent>
            <Typography variant="h6" gutterBottom>Run Details</Typography>
            <Typography variant="body2" component="pre" sx={{ p: 2, bgcolor: 'background.default', borderRadius: 1, overflow: 'auto', maxHeight: 400 }}>
              {JSON.stringify(selectedRun, null, 2)}
            </Typography>
          </CardContent>
        </Card>
      )}
    </Box>
  );
}
