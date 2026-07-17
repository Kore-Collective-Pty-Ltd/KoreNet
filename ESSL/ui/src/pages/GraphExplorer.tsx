import React, { useEffect, useState } from 'react';
import {
  Box, Card, CardContent, Grid, Typography, Table, TableBody,
  TableCell, TableContainer, TableHead, TableRow, Paper, Chip, CircularProgress,
} from '@mui/material';
import { graphClient } from '../api/client';
import { GraphStats, CentralityResult } from '../types';

export default function GraphExplorer() {
  const [stats, setStats] = useState<GraphStats | null>(null);
  const [centrality, setCentrality] = useState<CentralityResult[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [statsRes, centRes] = await Promise.all([
          graphClient.get('/graph/stats'),
          graphClient.get('/graph/centrality'),
        ]);
        setStats(statsRes.data);
        setCentrality(centRes.data);
      } catch (err) {
        console.error('Failed to fetch graph data', err);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  if (loading) return <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}><CircularProgress /></Box>;

  return (
    <Box>
      <Typography variant="h5" gutterBottom>Graph Explorer</Typography>

      <Grid container spacing={2} sx={{ mb: 3 }}>
        <Grid item xs={6} md={3}>
          <Card><CardContent>
            <Typography variant="h3" color="primary">{stats?.total_nodes || 0}</Typography>
            <Typography variant="body2" color="text.secondary">Total Nodes</Typography>
          </CardContent></Card>
        </Grid>
        <Grid item xs={6} md={3}>
          <Card><CardContent>
            <Typography variant="h3" color="secondary">{stats?.total_relationships || 0}</Typography>
            <Typography variant="body2" color="text.secondary">Relationships</Typography>
          </CardContent></Card>
        </Grid>
        <Grid item xs={6} md={3}>
          <Card><CardContent>
            <Typography variant="h3">{Object.keys(stats?.node_types || {}).length}</Typography>
            <Typography variant="body2" color="text.secondary">Node Types</Typography>
          </CardContent></Card>
        </Grid>
        <Grid item xs={6} md={3}>
          <Card><CardContent>
            <Typography variant="h3">{Object.keys(stats?.relationship_types || {}).length}</Typography>
            <Typography variant="body2" color="text.secondary">Edge Types</Typography>
          </CardContent></Card>
        </Grid>
      </Grid>

      {stats && (
        <Grid container spacing={2} sx={{ mb: 3 }}>
          <Grid item xs={12} md={6}>
            <Card><CardContent>
              <Typography variant="h6" gutterBottom>Node Types</Typography>
              <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
                {Object.entries(stats.node_types).map(([type, count]) => (
                  <Chip key={type} label={`${type}: ${count}`} variant="outlined" />
                ))}
              </Box>
            </CardContent></Card>
          </Grid>
          <Grid item xs={12} md={6}>
            <Card><CardContent>
              <Typography variant="h6" gutterBottom>Relationship Types</Typography>
              <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
                {Object.entries(stats.relationship_types).map(([type, count]) => (
                  <Chip key={type} label={`${type}: ${count}`} variant="outlined" color="secondary" />
                ))}
              </Box>
            </CardContent></Card>
          </Grid>
        </Grid>
      )}

      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>Centrality Rankings</Typography>
          <TableContainer component={Paper} sx={{ bgcolor: 'transparent' }}>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Rank</TableCell>
                  <TableCell>Name</TableCell>
                  <TableCell>Type</TableCell>
                  <TableCell align="right">In-Degree</TableCell>
                  <TableCell align="right">Out-Degree</TableCell>
                  <TableCell align="right">Total Degree</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {centrality.map((c, i) => (
                  <TableRow key={c.id}>
                    <TableCell>{i + 1}</TableCell>
                    <TableCell>{c.name}</TableCell>
                    <TableCell><Chip label={c.type} size="small" /></TableCell>
                    <TableCell align="right">{c.in_degree}</TableCell>
                    <TableCell align="right">{c.out_degree}</TableCell>
                    <TableCell align="right">{c.total_degree}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </CardContent>
      </Card>
    </Box>
  );
}
