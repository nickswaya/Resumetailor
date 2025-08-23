import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation } from '@tanstack/react-query';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Button,
  Grid,
  Alert,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Tabs,
  Tab,
  Chip,
  LinearProgress,
  Divider,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
} from '@mui/material';
import {
  Download as DownloadIcon,
  Visibility as PreviewIcon,
  Share as ShareIcon,
  Refresh as RefreshIcon,
  CheckCircle as SuccessIcon,
  Warning as WarningIcon,
  PictureAsPdf as PDFIcon,
  Description as DOCIcon,
  ArrowBack as BackIcon,
  Home as HomeIcon,
  AttachMoney as MoneyIcon,
} from '@mui/icons-material';

import CostSummary from '../../components/CostSummary/CostSummary';
import {
  WorkflowSession,
  WorkflowStatus,
  GeneratedDocument,
  DocumentType,
  DocumentFormat,
  CostSummary as CostSummaryType,
  GapAnalysis,
  SkillCategory,
  SkillLevel,
  Priority,
} from '../../types';
import apiService from '../../services/api';

const Results: React.FC = () => {
  const [selectedTab, setSelectedTab] = useState(0);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewDocument, setPreviewDocument] = useState<GeneratedDocument | null>(null);
  const [sessionId] = useState(() => sessionStorage.getItem('workflowSessionId') || 'demo-session');
  const navigate = useNavigate();

  // Mock data for demonstration
  const mockWorkflowSession: WorkflowSession = {
    id: sessionId,
    status: WorkflowStatus.COMPLETED,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    generated_documents: [
      {
        id: 'resume_1',
        type: DocumentType.RESUME,
        format: DocumentFormat.PDF,
        url: '/api/documents/resume_1.pdf',
        filename: 'tailored_resume.pdf',
        size: 245760,
        created_at: new Date().toISOString(),
      },
      {
        id: 'resume_2',
        type: DocumentType.RESUME,
        format: DocumentFormat.DOCX,
        url: '/api/documents/resume_2.docx',
        filename: 'tailored_resume.docx',
        size: 189440,
        created_at: new Date().toISOString(),
      },
      {
        id: 'cover_letter_1',
        type: DocumentType.COVER_LETTER,
        format: DocumentFormat.PDF,
        url: '/api/documents/cover_letter_1.pdf',
        filename: 'cover_letter.pdf',
        size: 98304,
        created_at: new Date().toISOString(),
      },
      {
        id: 'cover_letter_2',
        type: DocumentType.COVER_LETTER,
        format: DocumentFormat.DOCX,
        url: '/api/documents/cover_letter_2.docx',
        filename: 'cover_letter.docx',
        size: 76800,
        created_at: new Date().toISOString(),
      },
    ],
  };

  const mockCostSummary: CostSummaryType = {
    session_id: sessionId,
    total_cost: 0.0847,
    estimated_cost: 0.0750,
    cost_limit: 0.1000,
    currency: 'USD',
    cost_breakdown: [
      {
        component: 'resume_parser',
        operation: 'parse_pdf',
        provider: 'anthropic',
        model: 'claude-3-sonnet',
        input_tokens: 3420,
        output_tokens: 892,
        cost: 0.0156,
        timestamp: new Date().toISOString(),
      },
      {
        component: 'gap_identifier',
        operation: 'analyze_gaps',
        provider: 'anthropic',
        model: 'claude-3-sonnet',
        input_tokens: 4580,
        output_tokens: 1240,
        cost: 0.0201,
        timestamp: new Date().toISOString(),
      },
      {
        component: 'experience_optimizer',
        operation: 'optimize_content',
        provider: 'anthropic',
        model: 'claude-3-sonnet',
        input_tokens: 5120,
        output_tokens: 1680,
        cost: 0.0234,
        timestamp: new Date().toISOString(),
      },
      {
        component: 'cover_letter_agent',
        operation: 'generate_letter',
        provider: 'anthropic',
        model: 'claude-3-sonnet',
        input_tokens: 3890,
        output_tokens: 1120,
        cost: 0.0185,
        timestamp: new Date().toISOString(),
      },
      {
        component: 'quality_assurance',
        operation: 'review_content',
        provider: 'anthropic',
        model: 'claude-3-haiku',
        input_tokens: 2340,
        output_tokens: 456,
        cost: 0.0071,
        timestamp: new Date().toISOString(),
      },
    ],
  };

  const mockGapAnalysis: GapAnalysis = {
    overall_score: 8.2,
    missing_skills: [
      { id: '1', name: 'Machine Learning', category: SkillCategory.TECHNICAL, proficiency: SkillLevel.ADVANCED },
      { id: '2', name: 'AWS Certification', category: SkillCategory.CERTIFICATION, proficiency: SkillLevel.INTERMEDIATE },
    ],
    skill_gaps: [
      {
        required_skill: 'Python',
        current_level: SkillLevel.INTERMEDIATE,
        required_level: SkillLevel.ADVANCED,
        priority: Priority.HIGH,
        suggestions: ['Take advanced Python course', 'Work on ML projects'],
      },
      {
        required_skill: 'Leadership',
        current_level: SkillLevel.BEGINNER,
        required_level: SkillLevel.INTERMEDIATE,
        priority: Priority.MEDIUM,
        suggestions: ['Lead a small team project', 'Take management training'],
      },
    ],
    experience_gaps: [
      {
        area: 'Team Management',
        description: 'Limited experience managing cross-functional teams',
        priority: Priority.MEDIUM,
        suggestions: ['Seek team lead opportunities', 'Mentor junior developers'],
      },
    ],
    recommendations: [
      'Highlight your data analysis projects more prominently',
      'Add specific metrics to your achievements',
      'Consider getting AWS certification to strengthen cloud skills',
      'Emphasize your problem-solving approach in project descriptions',
    ],
  };

  const downloadMutation = useMutation({
    mutationFn: async (documentId: string) => {
      const blob = await apiService.downloadDocument(documentId);
      return { blob, documentId };
    },
    onSuccess: (data) => {
      const doc = mockWorkflowSession.generated_documents?.find(d => d.id === data.documentId);
      if (doc) {
        const url = window.URL.createObjectURL(data.blob);
        const a = document.createElement('a');
        a.style.display = 'none';
        a.href = url;
        a.download = doc.filename;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);
      }
    },
  });

  const handleDownload = (document: GeneratedDocument) => {
    downloadMutation.mutate(document.id);
  };

  const handlePreview = (document: GeneratedDocument) => {
    setPreviewDocument(document);
    setPreviewOpen(true);
  };

  const handleStartOver = () => {
    sessionStorage.clear();
    navigate('/');
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const getDocumentIcon = (format: DocumentFormat) => {
    return format === DocumentFormat.PDF ? <PDFIcon /> : <DOCIcon />;
  };

  const resumeDocuments = mockWorkflowSession.generated_documents?.filter(
    doc => doc.type === DocumentType.RESUME
  ) || [];

  const coverLetterDocuments = mockWorkflowSession.generated_documents?.filter(
    doc => doc.type === DocumentType.COVER_LETTER
  ) || [];

  const tabPanels = [
    { label: 'Documents', icon: <DownloadIcon /> },
    { label: 'Gap Analysis', icon: <WarningIcon /> },
    { label: 'Cost Summary', icon: <MoneyIcon /> },
  ];

  if (mockWorkflowSession.status === WorkflowStatus.ERROR) {
    return (
      <Box>
        <Alert severity="error" sx={{ mb: 3 }}>
          <Typography variant="h6" gutterBottom>
            Processing Failed
          </Typography>
          <Typography>
            We encountered an error while processing your request. Please try again or contact support if the issue persists.
          </Typography>
        </Alert>
        <Button variant="contained" onClick={() => navigate('/questionnaire')}>
          Try Again
        </Button>
      </Box>
    );
  }

  return (
    <Box>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 3 }}>
        <Box>
          <Typography variant="h3" gutterBottom>
            Your Tailored Resume is Ready!
          </Typography>
          <Typography variant="body1" color="text.secondary">
            Your resume has been successfully tailored for the job. Download your documents below.
          </Typography>
        </Box>
        <Chip
          icon={<SuccessIcon />}
          label="Completed"
          color="success"
          variant="outlined"
          size="medium"
        />
      </Box>

      <Tabs
        value={selectedTab}
        onChange={(_, newValue) => setSelectedTab(newValue)}
        sx={{ mb: 3 }}
      >
        {tabPanels.map((panel, index) => (
          <Tab key={index} label={panel.label} icon={panel.icon} />
        ))}
      </Tabs>

      {/* Documents Tab */}
      {selectedTab === 0 && (
        <Box>
          <Grid container spacing={3}>
            {/* Resume Documents */}
            <Grid size={{ xs: 12, md: 6 }}>
              <Card>
                <CardContent>
                  <Typography variant="h5" gutterBottom>
                    Tailored Resume
                  </Typography>
                  <Typography variant="body2" color="text.secondary" paragraph>
                    Your resume optimized for the job requirements with enhanced content and formatting.
                  </Typography>
                  
                  {resumeDocuments.map((document) => (
                    <Card key={document.id} variant="outlined" sx={{ mb: 2 }}>
                      <CardContent sx={{ p: 2 }}>
                        <Box sx={{ display: 'flex', alignItems: 'center', mb: 1 }}>
                          {getDocumentIcon(document.format)}
                          <Typography variant="subtitle1" sx={{ ml: 1, flexGrow: 1 }}>
                            {document.filename}
                          </Typography>
                          <Chip
                            label={document.format.toUpperCase()}
                            size="small"
                            color="primary"
                            variant="outlined"
                          />
                        </Box>
                        <Typography variant="body2" color="text.secondary" gutterBottom>
                          {formatFileSize(document.size)}
                        </Typography>
                        <Box sx={{ display: 'flex', gap: 1, mt: 1 }}>
                          <Button
                            size="small"
                            startIcon={<PreviewIcon />}
                            onClick={() => handlePreview(document)}
                          >
                            Preview
                          </Button>
                          <Button
                            size="small"
                            variant="contained"
                            startIcon={<DownloadIcon />}
                            onClick={() => handleDownload(document)}
                            disabled={downloadMutation.isPending}
                          >
                            Download
                          </Button>
                        </Box>
                      </CardContent>
                    </Card>
                  ))}
                </CardContent>
              </Card>
            </Grid>

            {/* Cover Letter Documents */}
            <Grid size={{ xs: 12, md: 6 }}>
              <Card>
                <CardContent>
                  <Typography variant="h5" gutterBottom>
                    Cover Letter
                  </Typography>
                  <Typography variant="body2" color="text.secondary" paragraph>
                    A personalized cover letter highlighting your fit for the specific role.
                  </Typography>
                  
                  {coverLetterDocuments.map((document) => (
                    <Card key={document.id} variant="outlined" sx={{ mb: 2 }}>
                      <CardContent sx={{ p: 2 }}>
                        <Box sx={{ display: 'flex', alignItems: 'center', mb: 1 }}>
                          {getDocumentIcon(document.format)}
                          <Typography variant="subtitle1" sx={{ ml: 1, flexGrow: 1 }}>
                            {document.filename}
                          </Typography>
                          <Chip
                            label={document.format.toUpperCase()}
                            size="small"
                            color="secondary"
                            variant="outlined"
                          />
                        </Box>
                        <Typography variant="body2" color="text.secondary" gutterBottom>
                          {formatFileSize(document.size)}
                        </Typography>
                        <Box sx={{ display: 'flex', gap: 1, mt: 1 }}>
                          <Button
                            size="small"
                            startIcon={<PreviewIcon />}
                            onClick={() => handlePreview(document)}
                          >
                            Preview
                          </Button>
                          <Button
                            size="small"
                            variant="contained"
                            startIcon={<DownloadIcon />}
                            onClick={() => handleDownload(document)}
                            disabled={downloadMutation.isPending}
                          >
                            Download
                          </Button>
                        </Box>
                      </CardContent>
                    </Card>
                  ))}
                </CardContent>
              </Card>
            </Grid>
          </Grid>

          <Card sx={{ mt: 3 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Next Steps
              </Typography>
              <List>
                <ListItem>
                  <ListItemIcon>
                    <SuccessIcon color="success" />
                  </ListItemIcon>
                  <ListItemText
                    primary="Review Your Documents"
                    secondary="Download and review both your tailored resume and cover letter"
                  />
                </ListItem>
                <ListItem>
                  <ListItemIcon>
                    <SuccessIcon color="success" />
                  </ListItemIcon>
                  <ListItemText
                    primary="Check Gap Analysis"
                    secondary="Review the identified gaps and recommendations for improvement"
                  />
                </ListItem>
                <ListItem>
                  <ListItemIcon>
                    <SuccessIcon color="success" />
                  </ListItemIcon>
                  <ListItemText
                    primary="Apply with Confidence"
                    secondary="Your resume is now optimized for this specific job opportunity"
                  />
                </ListItem>
              </List>
            </CardContent>
          </Card>
        </Box>
      )}

      {/* Gap Analysis Tab */}
      {selectedTab === 1 && (
        <Box>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h5" gutterBottom>
                Gap Analysis Results
              </Typography>
              <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                <Typography variant="h3" color="primary" sx={{ mr: 2 }}>
                  {mockGapAnalysis.overall_score}/10
                </Typography>
                <Box sx={{ flexGrow: 1 }}>
                  <Typography variant="body2" color="text.secondary">
                    Overall Match Score
                  </Typography>
                  <LinearProgress
                    variant="determinate"
                    value={mockGapAnalysis.overall_score * 10}
                    sx={{ height: 8, borderRadius: 4 }}
                  />
                </Box>
              </Box>
            </CardContent>
          </Card>

          <Grid container spacing={3}>
            <Grid size={{ xs: 12, md: 6 }}>
              <Card>
                <CardContent>
                  <Typography variant="h6" gutterBottom>
                    Recommendations
                  </Typography>
                  <List>
                    {mockGapAnalysis.recommendations.map((rec, index) => (
                      <ListItem key={index}>
                        <ListItemIcon>
                          <SuccessIcon color="primary" />
                        </ListItemIcon>
                        <ListItemText primary={rec} />
                      </ListItem>
                    ))}
                  </List>
                </CardContent>
              </Card>
            </Grid>

            <Grid size={{ xs: 12, md: 6 }}>
              <Card>
                <CardContent>
                  <Typography variant="h6" gutterBottom>
                    Areas for Improvement
                  </Typography>
                  {mockGapAnalysis.skill_gaps.map((gap, index) => (
                    <Alert key={index} severity="info" sx={{ mb: 2 }}>
                      <Typography variant="subtitle2">
                        {gap.required_skill}
                      </Typography>
                      <Typography variant="body2">
                        Current: {gap.current_level} → Target: {gap.required_level}
                      </Typography>
                      <Typography variant="caption">
                        Suggestions: {gap.suggestions.join(', ')}
                      </Typography>
                    </Alert>
                  ))}
                </CardContent>
              </Card>
            </Grid>
          </Grid>
        </Box>
      )}

      {/* Cost Summary Tab */}
      {selectedTab === 2 && (
        <CostSummary costSummary={mockCostSummary} />
      )}

      <Divider sx={{ my: 4 }} />

      {/* Action Buttons */}
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Button
          variant="outlined"
          size="medium"
          startIcon={<HomeIcon />}
          onClick={() => navigate('/')}
        >
          Back to Home
        </Button>
        <Button
          variant="outlined"
          size="medium"
          startIcon={<RefreshIcon />}
          onClick={handleStartOver}
        >
          Start New Resume
        </Button>
      </Box>

      {/* Preview Dialog */}
      <Dialog
        open={previewOpen}
        onClose={() => setPreviewOpen(false)}
        maxWidth="md"
        fullWidth
      >
        <DialogTitle>
          Document Preview: {previewDocument?.filename}
        </DialogTitle>
        <DialogContent>
          <Box
            sx={{
              height: 400,
              backgroundColor: 'grey.100',
              borderRadius: 1,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <Typography variant="h6" color="text.secondary">
              Document Preview Coming Soon
            </Typography>
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setPreviewOpen(false)}>Close</Button>
          {previewDocument && (
            <Button
              variant="contained"
              startIcon={<DownloadIcon />}
              onClick={() => {
                handleDownload(previewDocument);
                setPreviewOpen(false);
              }}
            >
              Download
            </Button>
          )}
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default Results;