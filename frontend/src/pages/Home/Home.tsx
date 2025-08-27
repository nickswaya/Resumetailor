import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box,
  Typography,
  Card,
  CardContent,
  CardActions,
  Button,
  Grid,
  Container,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Chip,
} from '@mui/material';
import {
  Upload as UploadIcon,
  AutoFixHigh as AIIcon,
  Download as DownloadIcon,
  Speed as SpeedIcon,
  Security as SecurityIcon,
  Savings as SavingsIcon,
  CheckCircle as CheckIcon,
  Edit as EditIcon,
} from '@mui/icons-material';

const Home: React.FC = () => {
  const navigate = useNavigate();

  const features = [
    {
      icon: AIIcon,
      title: 'AI-Powered Analysis',
      description: 'Advanced AI analyzes your resume and job requirements to identify gaps and opportunities.',
    },
    {
      icon: SpeedIcon,
      title: 'Quick Turnaround',
      description: 'Get your tailored resume and cover letter in minutes, not hours.',
    },
    {
      icon: SecurityIcon,
      title: 'Privacy First',
      description: 'Your data is processed securely and never stored permanently.',
    },
    {
      icon: SavingsIcon,
      title: 'Cost Transparent',
      description: 'Real-time cost tracking with detailed breakdowns of AI usage.',
    },
  ];

  const steps = [
    'Enter your resume details manually OR upload a PDF',
    'Paste the job description you\'re applying for',
    'Choose from professional templates',
    'Complete AI-generated personalized questionnaire',
    'Download your tailored resume and cover letter',
  ];

  return (
    <Container maxWidth="lg">
      <Box sx={{ textAlign: 'center', mb: 6 }}>
        <Typography variant="h2" component="h1" gutterBottom>
          AI-Powered Resume Tailoring System
        </Typography>
        <Typography variant="h5" color="text.secondary" paragraph>
          Transform your resume to match any job description with the power of AI
        </Typography>
        <Box sx={{ mt: 4 }}>
          <Button
            variant="contained"
            size="large"
            startIcon={<EditIcon />}
            onClick={() => navigate('/manual-entry')}
            sx={{ mr: 2 }}
          >
            Enter Resume Details
          </Button>
          <Button
            variant="outlined"
            size="large"
            startIcon={<UploadIcon />}
            onClick={() => navigate('/upload')}
            sx={{ mr: 2 }}
          >
            Upload PDF
          </Button>
          <Button
            variant="outlined"
            size="large"
            onClick={() => navigate('/templates')}
          >
            View Templates
          </Button>
        </Box>
      </Box>

      <Grid container spacing={4} sx={{ mb: 6 }}>
        {features.map((feature, index) => {
          const Icon = feature.icon;
          return (
            <Grid size={{ xs: 12, sm: 6, md: 3 }} key={index}>
              <Card sx={{ height: '100%', textAlign: 'center' }}>
                <CardContent>
                  <Icon sx={{ fontSize: 48, color: 'primary.main', mb: 2 }} />
                  <Typography variant="h6" gutterBottom>
                    {feature.title}
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    {feature.description}
                  </Typography>
                </CardContent>
              </Card>
            </Grid>
          );
        })}
      </Grid>

      <Grid container spacing={4} sx={{ mb: 6 }}>
        <Grid size={{ xs: 12, md: 6 }}>
          <Card>
            <CardContent>
              <Typography variant="h5" gutterBottom>
                How It Works
              </Typography>
              <List>
                {steps.map((step, index) => (
                  <ListItem key={index} sx={{ pl: 0 }}>
                    <ListItemIcon>
                      <Chip
                        label={index + 1}
                        color="primary"
                        size="small"
                        sx={{ mr: 1 }}
                      />
                    </ListItemIcon>
                    <ListItemText primary={step} />
                  </ListItem>
                ))}
              </List>
            </CardContent>
            <CardActions>
              <Button
                variant="contained"
                fullWidth
                startIcon={<EditIcon />}
                onClick={() => navigate('/manual-entry')}
              >
                Start Now - Enter Resume Details
              </Button>
            </CardActions>
          </Card>
        </Grid>

        <Grid size={{ xs: 12, md: 6 }}>
          <Card>
            <CardContent>
              <Typography variant="h5" gutterBottom>
                What You'll Get
              </Typography>
              <List>
                <ListItem sx={{ pl: 0 }}>
                  <ListItemIcon>
                    <CheckIcon color="success" />
                  </ListItemIcon>
                  <ListItemText primary="Tailored resume optimized for the specific job" />
                </ListItem>
                <ListItem sx={{ pl: 0 }}>
                  <ListItemIcon>
                    <CheckIcon color="success" />
                  </ListItemIcon>
                  <ListItemText primary="Custom cover letter highlighting your fit" />
                </ListItem>
                <ListItem sx={{ pl: 0 }}>
                  <ListItemIcon>
                    <CheckIcon color="success" />
                  </ListItemIcon>
                  <ListItemText primary="Gap analysis with improvement suggestions" />
                </ListItem>
                <ListItem sx={{ pl: 0 }}>
                  <ListItemIcon>
                    <CheckIcon color="success" />
                  </ListItemIcon>
                  <ListItemText primary="Professional formatting in multiple formats" />
                </ListItem>
                <ListItem sx={{ pl: 0 }}>
                  <ListItemIcon>
                    <CheckIcon color="success" />
                  </ListItemIcon>
                  <ListItemText primary="Detailed cost breakdown and transparency" />
                </ListItem>
              </List>
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      <Box sx={{ textAlign: 'center', py: 4, backgroundColor: 'grey.50', borderRadius: 2 }}>
        <Typography variant="h4" gutterBottom>
          Ready to Land Your Dream Job?
        </Typography>
        <Typography variant="body1" color="text.secondary" paragraph>
          Join thousands of professionals who have successfully tailored their resumes with AI
        </Typography>
        <Button
          variant="contained"
          size="large"
          startIcon={<EditIcon />}
          onClick={() => navigate('/manual-entry')}
          sx={{ mr: 2 }}
        >
          Enter Resume Details
        </Button>
        <Button
          variant="outlined"
          size="large"
          startIcon={<UploadIcon />}
          onClick={() => navigate('/upload')}
        >
          Upload PDF Instead
        </Button>
      </Box>
    </Container>
  );
};

export default Home;