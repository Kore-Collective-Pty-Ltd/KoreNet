import React, { useEffect, useState } from 'react';
import {
  Box, Button, Card, CardContent, Dialog, DialogActions, DialogContent,
  DialogTitle, Grid, TextField, Typography, List, ListItem, ListItemText,
  Chip, IconButton, Alert,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import PlayArrowIcon from '@mui/icons-material/PlayArrow';
import apiClient from '../api/client';
import { Project, Scenario } from '../types';

const SCENARIO_TEMPLATE = JSON.stringify({
  initial_shocks: {},
  shock_ranges: {},
  max_steps: 30,
  monte_carlo_iterations: 200,
}, null, 2);

export default function ScenarioBuilder() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [selectedProject, setSelectedProject] = useState<string>('');
  const [open, setOpen] = useState(false);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [paramsJson, setParamsJson] = useState(SCENARIO_TEMPLATE);
  const [jsonError, setJsonError] = useState('');

  useEffect(() => {
    apiClient.get('/projects/').then(res => {
      setProjects(res.data);
      if (res.data.length > 0) setSelectedProject(res.data[0].id);
    });
  }, []);

  useEffect(() => {
    if (selectedProject) {
      apiClient.get(`/projects/${selectedProject}/scenarios/`).then(res => setScenarios(res.data));
    }
  }, [selectedProject]);

  const handleCreate = async () => {
    try {
      const params = JSON.parse(paramsJson);
      setJsonError('');
      await apiClient.post(`/projects/${selectedProject}/scenarios/`, { name, description, params });
      setOpen(false);
      setName('');
      setDescription('');
      setParamsJson(SCENARIO_TEMPLATE);
      apiClient.get(`/projects/${selectedProject}/scenarios/`).then(res => setScenarios(res.data));
    } catch (err: any) {
      if (err instanceof SyntaxError) setJsonError('Invalid JSON');
      else console.error(err);
    }
  };

  const handleRun = async (scenarioId: string) => {
    try {
      await apiClient.post('/runs/start', { scenario_id: scenarioId });
      alert('Run started! Check the Runs page for results.');
    } catch (err) {
      console.error('Failed to start run', err);
    }
  };

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h5">Scenario Builder</Typography>
        <Button variant="contained" startIcon={<AddIcon />} onClick={() => setOpen(true)} disabled={!selectedProject}>
          New Scenario
        </Button>
      </Box>

      {projects.length > 0 && (
        <Box sx={{ mb: 2, display: 'flex', gap: 1 }}>
          {projects.map(p => (
            <Chip key={p.id} label={p.name} variant={selectedProject === p.id ? 'filled' : 'outlined'}
              color={selectedProject === p.id ? 'primary' : 'default'}
              onClick={() => setSelectedProject(p.id)} />
          ))}
        </Box>
      )}

      <Grid container spacing={2}>
        {scenarios.map((s) => (
          <Grid item xs={12} md={6} key={s.id}>
            <Card>
              <CardContent>
                <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <Typography variant="h6">{s.name}</Typography>
                  <IconButton color="primary" onClick={() => handleRun(s.id)}><PlayArrowIcon /></IconButton>
                </Box>
                <Typography variant="body2" color="text.secondary">{s.description}</Typography>
                <Typography variant="caption" component="pre" sx={{ mt: 1, p: 1, bgcolor: 'background.default', borderRadius: 1, overflow: 'auto', maxHeight: 200 }}>
                  {JSON.stringify(s.params, null, 2)}
                </Typography>
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>

      <Dialog open={open} onClose={() => setOpen(false)} maxWidth="md" fullWidth>
        <DialogTitle>Create Scenario</DialogTitle>
        <DialogContent>
          <TextField fullWidth label="Name" value={name} onChange={e => setName(e.target.value)} margin="normal" />
          <TextField fullWidth label="Description" value={description} onChange={e => setDescription(e.target.value)} margin="normal" multiline rows={2} />
          {jsonError && <Alert severity="error" sx={{ my: 1 }}>{jsonError}</Alert>}
          <TextField fullWidth label="Parameters (JSON)" value={paramsJson} onChange={e => setParamsJson(e.target.value)}
            margin="normal" multiline rows={12} sx={{ fontFamily: 'monospace' }} />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpen(false)}>Cancel</Button>
          <Button variant="contained" onClick={handleCreate} disabled={!name}>Create</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
