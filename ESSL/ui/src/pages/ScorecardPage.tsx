import React, { useEffect, useState } from 'react';
import {
  Box, Card, CardContent, CircularProgress, Grid, Typography, Table,
  TableBody, TableCell, TableContainer, TableHead, TableRow, Paper, Chip, LinearProgress,
} from '@mui/material';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { scoreClient } from '../api/client';

export default function ScorecardPage() {
  const [criticality, setCriticality] = useState<any[]>([]);
  const [fragility, setFragility] = useState<any[]>([]);
  const [recommendations, setRecommendations] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [critRes, fragRes, recRes] = await Promise.all([
          scoreClient.get('/scoring/criticality'),
          scoreClient.get('/scoring/fragility'),
          scoreClient.get('/scoring/recommendations'),
        ]);
        setCriticality(critRes.data);
        setFragility(fragRes.data);
        setRecommendations(recRes.data);
      } catch (err) {
        console.error('Failed to fetch scores', err);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  if (loading) return <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}><CircularProgress /></Box>;

  const chartData = criticality.slice(0, 10).map(c => ({
    name: c.entity_name.length > 15 ? c.entity_name.slice(0, 15) + '...' : c.entity_name,
    criticality: c.criticality_score,
  }));

  const fragChartData = fragility.slice(0, 10).map(f => ({
    name: f.entity_name.length > 15 ? f.entity_name.slice(0, 15) + '...' : f.entity_name,
    fragility: f.fragility_score,
  }));

  const priorityColors: Record<string, 'error' | 'warning' | 'info' | 'success'> = {
    critical: 'error', high: 'warning', medium: 'info', low: 'success',
  };

  return (
    <Box>
      <Typography variant="h5" gutterBottom>Scorecard</Typography>

      <Grid container spacing={2} sx={{ mb: 3 }}>
        <Grid item xs={12} md={6}>
          <Card><CardContent>
            <Typography variant="h6" gutterBottom>Top Criticality Scores</Typography>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" angle={-45} textAnchor="end" height={80} fontSize={11} />
                <YAxis />
                <Tooltip />
                <Bar dataKey="criticality" fill="#00bcd4" />
              </BarChart>
            </ResponsiveContainer>
          </CardContent></Card>
        </Grid>
        <Grid item xs={12} md={6}>
          <Card><CardContent>
            <Typography variant="h6" gutterBottom>Top Fragility Scores</Typography>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={fragChartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" angle={-45} textAnchor="end" height={80} fontSize={11} />
                <YAxis />
                <Tooltip />
                <Bar dataKey="fragility" fill="#ff9800" />
              </BarChart>
            </ResponsiveContainer>
          </CardContent></Card>
        </Grid>
      </Grid>

      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Typography variant="h6" gutterBottom>Recommendations</Typography>
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Priority</TableCell>
                  <TableCell>Entity</TableCell>
                  <TableCell>Type</TableCell>
                  <TableCell>Action</TableCell>
                  <TableCell>Cost</TableCell>
                  <TableCell>Impact</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {recommendations.slice(0, 15).map((rec, i) => (
                  <TableRow key={i}>
                    <TableCell><Chip label={rec.priority} color={priorityColors[rec.priority] || 'default'} size="small" /></TableCell>
                    <TableCell>{rec.entity_name}</TableCell>
                    <TableCell>{rec.recommendation_type}</TableCell>
                    <TableCell sx={{ maxWidth: 300 }}>{rec.description}</TableCell>
                    <TableCell>{rec.estimated_cost}</TableCell>
                    <TableCell>{rec.estimated_impact}</TableCell>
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
