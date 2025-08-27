import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation } from '@tanstack/react-query';
import {
  Box,
  Typography,
  Card,
  CardContent,
  TextField,
  Button,
  Alert,
  FormControl,
  FormLabel,
  RadioGroup,
  FormControlLabel,
  Radio,
  Chip,
  CircularProgress,
  Tabs,
  Tab,
  Divider,
} from '@mui/material';
import {
  ArrowForward as NextIcon,
  ArrowBack as BackIcon,
  Link as LinkIcon,
  Description as TextIcon,
  AutoFixHigh as AIIcon,
} from '@mui/icons-material';

import { JobDescription as JobDescriptionType, FormValidation } from '../../types';
import apiService from '../../services/api';

interface TabPanelProps {
  children?: React.ReactNode;
  index: number;
  value: number;
}

const TabPanel: React.FC<TabPanelProps> = ({ children, value, index }) => {
  return (
    <div role="tabpanel" hidden={value !== index}>
      {value === index && <Box sx={{ pt: 3 }}>{children}</Box>}
    </div>
  );
};

const JobDescription: React.FC = () => {
  const [tabValue, setTabValue] = useState(0);
  const [jobDescription, setJobDescription] = useState('');
  const [jobUrl, setJobUrl] = useState('');
  const [extractedData, setExtractedData] = useState<JobDescriptionType | null>(null);
  const [validation, setValidation] = useState<FormValidation>({
    isValid: false,
    errors: {},
    touched: {},
  });
  const navigate = useNavigate();

  // Load saved data on component mount
  useEffect(() => {
    const savedJobDescription = sessionStorage.getItem('jobDescription');
    if (savedJobDescription) {
      const parsed = JSON.parse(savedJobDescription);
      setJobDescription(parsed.description || '');
      setExtractedData(parsed);
      validateForm(parsed.description || '');
    }
  }, []);

  const scrapeJobMutation = useMutation({
    mutationFn: async (url: string) => {
      // This would call your web scraper service
      return apiService.post('/web-scraper/extract-job', { url });
    },
    onSuccess: (data) => {
      setJobDescription(data.description);
      setExtractedData({
        id: Date.now().toString(),
        title: data.title,
        company: data.company,
        description: data.description,
        requirements: data.requirements || [],
        preferred_qualifications: data.preferred_qualifications || [],
        location: data.location,
        salary_range: data.salary_range,
        url: jobUrl,
      });
      validateForm(data.description);
    },
    onError: (error: any) => {
      console.error('Failed to scrape job posting:', error);
    },
  });

  const validateForm = (description: string) => {
    const errors: Record<string, string> = {};
    
    if (!description.trim()) {
      errors.jobDescription = 'Job description is required';
    } else if (description.trim().length < 100) {
      errors.jobDescription = 'Job description should be at least 100 characters';
    }

    const isValid = Object.keys(errors).length === 0;

    setValidation({
      isValid,
      errors,
      touched: { jobDescription: true },
    });
  };

  const handleJobDescriptionChange = (event: React.ChangeEvent<HTMLTextAreaElement>) => {
    const value = event.target.value;
    setJobDescription(value);
    validateForm(value);
    
    // Clear extracted data if user manually edits
    if (extractedData) {
      setExtractedData(null);
    }
  };

  const handleJobUrlSubmit = () => {
    if (jobUrl.trim()) {
      scrapeJobMutation.mutate(jobUrl);
    }
  };

  const handleNext = () => {
    if (validation.isValid) {
      const jobData: JobDescriptionType = extractedData || {
        id: Date.now().toString(),
        title: 'Manual Entry',
        company: 'Unknown',
        description: jobDescription,
        requirements: [],
      };

      console.log('=== JOB DESCRIPTION SUBMISSION ===');
      console.log('Job data to store:', JSON.stringify(jobData, null, 2));
      
      sessionStorage.setItem('jobDescription', JSON.stringify(jobData));
      
      console.log('Job description stored in sessionStorage');
      console.log('jobDescription key exists:', !!sessionStorage.getItem('jobDescription'));
      
      navigate('/templates');
    }
  };

  const handleBack = () => {
    navigate('/upload');
  };

  const parseRequirements = (description: string): string[] => {
    // Simple regex to extract requirements (this could be enhanced with AI)
    const requirements: string[] = [];
    const lines = description.split('\n');
    
    for (const line of lines) {
      const trimmed = line.trim();
      if (trimmed.match(/^[\-\*•]\s+|^\d+\.\s+/) && trimmed.length > 10) {
        requirements.push(trimmed.replace(/^[\-\*•]\s+|\d+\.\s+/, ''));
      }
    }
    
    return requirements.slice(0, 10); // Limit to first 10 requirements
  };

  const detectedRequirements = jobDescription ? parseRequirements(jobDescription) : [];

  return (
    <Box>
      <Typography variant="h3" gutterBottom>
        Job Description
      </Typography>
      <Typography variant="body1" color="text.secondary" paragraph>
        Provide the job description for the position you're applying to. This will help our AI understand the requirements and tailor your resume accordingly.
      </Typography>

      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Tabs value={tabValue} onChange={(_, newValue) => setTabValue(newValue)} sx={{ mb: 2 }}>
            <Tab icon={<LinkIcon />} label="From Job URL" />
            <Tab icon={<TextIcon />} label="Paste Text" />
          </Tabs>

          <TabPanel value={tabValue} index={0}>
            <Typography variant="h6" gutterBottom>
              Extract from Job Posting URL
            </Typography>
            <Typography variant="body2" color="text.secondary" paragraph>
              Paste the URL of the job posting and we'll automatically extract the job description.
            </Typography>
            <Box sx={{ display: 'flex', gap: 2, alignItems: 'flex-start' }}>
              <TextField
                fullWidth
                label="Job Posting URL"
                placeholder="https://example.com/jobs/software-engineer"
                value={jobUrl}
                onChange={(e) => setJobUrl(e.target.value)}
                disabled={scrapeJobMutation.isPending}
              />
              <Button
                variant="contained"
                onClick={handleJobUrlSubmit}
                disabled={!jobUrl.trim() || scrapeJobMutation.isPending}
                startIcon={scrapeJobMutation.isPending ? <CircularProgress size={20} /> : <LinkIcon />}
                sx={{ minWidth: 120 }}
              >
                Extract
              </Button>
            </Box>
            {scrapeJobMutation.isError && (
              <Alert severity="warning" sx={{ mt: 2 }}>
                Could not extract job description from URL. Please try pasting the text directly.
              </Alert>
            )}
          </TabPanel>

          <TabPanel value={tabValue} index={1}>
            <Typography variant="h6" gutterBottom>
              Paste Job Description
            </Typography>
            <Typography variant="body2" color="text.secondary" paragraph>
              Copy and paste the complete job description, including requirements and qualifications.
            </Typography>
            <TextField
              fullWidth
              multiline
              rows={12}
              label="Job Description"
              placeholder="Enter the complete job description here..."
              value={jobDescription}
              onChange={handleJobDescriptionChange}
              error={validation.touched.jobDescription && !!validation.errors.jobDescription}
              helperText={validation.touched.jobDescription && validation.errors.jobDescription}
            />
          </TabPanel>
        </CardContent>
      </Card>

      {extractedData && (
        <Card sx={{ mb: 3 }}>
          <CardContent>
            <Typography variant="h5" gutterBottom>
              <AIIcon sx={{ mr: 1, verticalAlign: 'middle' }} />
              Extracted Job Information
            </Typography>
            <Alert severity="success" sx={{ mb: 2 }}>
              Successfully extracted job information from the posting.
            </Alert>
            
            <Box sx={{ mb: 2 }}>
              <Typography variant="subtitle1" gutterBottom>
                <strong>Position:</strong> {extractedData.title}
              </Typography>
              <Typography variant="subtitle1" gutterBottom>
                <strong>Company:</strong> {extractedData.company}
              </Typography>
              {extractedData.location && (
                <Typography variant="subtitle1" gutterBottom>
                  <strong>Location:</strong> {extractedData.location}
                </Typography>
              )}
              {extractedData.salary_range && (
                <Typography variant="subtitle1" gutterBottom>
                  <strong>Salary:</strong> {extractedData.salary_range}
                </Typography>
              )}
            </Box>

            {extractedData.requirements && extractedData.requirements.length > 0 && (
              <Box>
                <Typography variant="subtitle1" gutterBottom>
                  <strong>Key Requirements:</strong>
                </Typography>
                <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
                  {extractedData.requirements.slice(0, 8).map((req, index) => (
                    <Chip key={index} label={req} size="small" color="primary" variant="outlined" />
                  ))}
                </Box>
              </Box>
            )}
          </CardContent>
        </Card>
      )}

      {detectedRequirements.length > 0 && !extractedData && (
        <Card sx={{ mb: 3 }}>
          <CardContent>
            <Typography variant="h6" gutterBottom>
              Detected Requirements
            </Typography>
            <Typography variant="body2" color="text.secondary" paragraph>
              We've identified the following key requirements from the job description:
            </Typography>
            <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
              {detectedRequirements.map((req, index) => (
                <Chip key={index} label={req} size="small" color="secondary" variant="outlined" />
              ))}
            </Box>
          </CardContent>
        </Card>
      )}

      <Divider sx={{ my: 3 }} />

      <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
        <Button
          variant="outlined"
          size="large"
          startIcon={<BackIcon />}
          onClick={handleBack}
        >
          Back to Upload
        </Button>
        <Button
          variant="contained"
          size="large"
          endIcon={<NextIcon />}
          onClick={handleNext}
          disabled={!validation.isValid}
        >
          Continue to Templates
        </Button>
      </Box>
    </Box>
  );
};

export default JobDescription;