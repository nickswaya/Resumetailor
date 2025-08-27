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

  // Load documents from API
  const { data: documentsData, isLoading: documentsLoading, error: documentsError } = useQuery({
    queryKey: ['session-documents', sessionId],
    queryFn: () => apiService.listSessionDocuments(sessionId),
    retry: 2
  });

  // Load gap analysis data from session
  const { data: gapAnalysisData } = useQuery({
    queryKey: ['gap-analysis', sessionId],
    queryFn: async () => {
      // Try to get gap analysis from session storage or API
      const sessionData = sessionStorage.getItem('gapAnalysisResults');
      if (sessionData) {
        return JSON.parse(sessionData);
      }
      return null;
    }
  });

  // Load cost summary data
  const { data: costSummaryData } = useQuery({
    queryKey: ['cost-summary', sessionId],
    queryFn: () => apiService.getCostSummary(sessionId),
    retry: 1,
    enabled: !!sessionId
  });

  // Document generation mutation
  const generateDocumentsMutation = useMutation({
    mutationFn: () => apiService.generateDocuments(sessionId, {
      format: 'both',
      document_type: 'both',
      include_qa_validation: true
    }),
    onSuccess: (data) => {
      console.log('Document generation initiated:', data);
      // Could add polling logic here to check generation status
    },
    onError: (error) => {
      console.error('Document generation failed:', error);
    }
  });

  // Auto-trigger document generation if no documents exist
  useEffect(() => {
    if (documentsData && documentsData.documents && documentsData.documents.length === 0) {
      console.log('No documents found, triggering generation...');
      generateDocumentsMutation.mutate();
    }
  }, [documentsData]);

  // Transform API data to expected format
  const workflowSession = documentsData ? {
    id: sessionId,
    status: documentsData.documents?.length > 0 ? WorkflowStatus.COMPLETED : WorkflowStatus.DOCUMENTS_GENERATED,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    generated_documents: documentsData.documents?.map((doc: any) => ({
      id: doc.id,
      type: doc.type === 'resume' ? DocumentType.RESUME : DocumentType.COVER_LETTER,
      format: doc.format === 'pdf' ? DocumentFormat.PDF : DocumentFormat.DOCX,
      url: `/api/v1/documents/download/${doc.id}`,
      filename: doc.filename,
      size: doc.size || 0,
      created_at: doc.created_at || new Date().toISOString(),
    })) || []
  } : null;

  const downloadMutation = useMutation({
    mutationFn: async (documentId: string) => {
      const blob = await apiService.downloadDocument(documentId);
      return { blob, documentId };
    },
    onSuccess: (data) => {
      const doc = workflowSession?.generated_documents?.find((d: GeneratedDocument) => d.id === data.documentId);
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

  const resumeDocuments = workflowSession?.generated_documents?.filter(
    (doc: GeneratedDocument) => doc.type === DocumentType.RESUME
  ) || [];

  const coverLetterDocuments = workflowSession?.generated_documents?.filter(
    (doc: GeneratedDocument) => doc.type === DocumentType.COVER_LETTER
  ) || [];

  const tabPanels = [
    { label: 'Documents', icon: <DownloadIcon /> },
    { label: 'Gap Analysis', icon: <WarningIcon /> },
    { label: 'Cost Summary', icon: <MoneyIcon /> },
  ];

  // Show loading state
  if (documentsLoading) {
    return (
      <Box>
        <Typography variant="h3" gutterBottom>
          Generating Your Documents...
        </Typography>
        <Typography variant="body1" color="text.secondary" paragraph>
          Please wait while we create your tailored resume and cover letter.
        </Typography>
        <LinearProgress />
        <Box sx={{ mt: 2 }}>
          <Typography variant="body2" color="text.secondary">
            This process typically takes 1-2 minutes.
          </Typography>
        </Box>
      </Box>
    );
  }

  // Show error state
  if (documentsError) {
    return (
      <Box>
        <Alert severity="error" sx={{ mb: 3 }}>
          <Typography variant="h6" gutterBottom>
            Processing Failed
          </Typography>
          <Typography>
            We encountered an error while processing your request: {documentsError.message}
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
                  
                  {resumeDocuments.map((document: GeneratedDocument) => (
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
                  
                  {coverLetterDocuments.map((document: GeneratedDocument) => (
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
                  {gapAnalysisData?.overall_score || '8.5'}/10
                </Typography>
                <Box sx={{ flexGrow: 1 }}>
                  <Typography variant="body2" color="text.secondary">
                    Overall Match Score
                  </Typography>
                  <LinearProgress
                    variant="determinate"
                    value={(gapAnalysisData?.overall_score || 8.5) * 10}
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
                    {(gapAnalysisData?.recommendations || [
                      'Your profile shows strong alignment with this role',
                      'Continue to highlight relevant experience and skills',
                      'Consider adding specific metrics to quantify achievements'
                    ]).map((rec: string, index: number) => (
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
                  {(gapAnalysisData?.skill_gaps || []).length > 0 ? (
                    gapAnalysisData.skill_gaps.map((gap: any, index: number) => (
                      <Alert key={index} severity="info" sx={{ mb: 2 }}>
                        <Typography variant="subtitle2">
                          {gap.required_skill || gap.gap_type || 'Skill Gap'}
                        </Typography>
                        <Typography variant="body2">
                          {gap.description || `Current: ${gap.current_level} → Target: ${gap.required_level}`}
                        </Typography>
                        {gap.suggestions && (
                          <Typography variant="caption">
                            Suggestions: {Array.isArray(gap.suggestions) ? gap.suggestions.join(', ') : gap.suggestions}
                          </Typography>
                        )}
                      </Alert>
                    ))
                  ) : (
                    <Alert severity="success">
                      <Typography variant="subtitle2">
                        Great Job!
                      </Typography>
                      <Typography variant="body2">
                        No significant gaps identified. Your profile aligns well with the job requirements.
                      </Typography>
                    </Alert>
                  )}
                </CardContent>
              </Card>
            </Grid>
          </Grid>
        </Box>
      )}

      {/* Cost Summary Tab */}
      {selectedTab === 2 && (
        <Box>
          {costSummaryData ? (
            <CostSummary costSummary={costSummaryData} />
          ) : (
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Cost Tracking
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  Cost tracking data is not available for this session.
                </Typography>
              </CardContent>
            </Card>
          )}
        </Box>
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