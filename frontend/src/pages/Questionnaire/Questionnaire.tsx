import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import {
  Box,
  Typography,
  Button,
  Tabs,
  Tab,
  Card,
  CardContent,
  Alert,
  LinearProgress,
  Chip,
  Divider,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
} from '@mui/material';
import {
  ArrowForward as NextIcon,
  ArrowBack as BackIcon,
  Save as SaveIcon,
  CheckCircle as CompletedIcon,
} from '@mui/icons-material';

import ProgressIndicator from '../../components/ProgressIndicator/ProgressIndicator';
import QuestionCard from '../../components/Questionnaire/QuestionCard';
import {
  QuestionnaireQuestion,
  QuestionnaireResponse,
  QuestionCategory,
  QuestionType,
  FormValidation,
} from '../../types';
import apiService from '../../services/api';

const Questionnaire: React.FC = () => {
  const [currentTab, setCurrentTab] = useState(0);
  const [responses, setResponses] = useState<Record<string, QuestionnaireResponse>>({});
  const [validation, setValidation] = useState<FormValidation>({
    isValid: false,
    errors: {},
    touched: {},
  });
  const [saveDialogOpen, setSaveDialogOpen] = useState(false);
  const [sessionId] = useState(() => sessionStorage.getItem('workflowSessionId') || 'demo-session');
  const navigate = useNavigate();

  // Load gap analysis and generate questionnaire
  const { data: questionnaireData, isLoading: questionnaireLoading, error: questionnaireError } = useQuery({
    queryKey: ['questionnaire', sessionId],
    queryFn: async () => {
      // First, check if we need to run gap analysis
      console.log('=== DEBUGGING SESSION STORAGE ===');
      console.log('All sessionStorage keys:', Object.keys(sessionStorage));
      
      const resumeData = sessionStorage.getItem('manualResumeData') || sessionStorage.getItem('parsedResumeData') || sessionStorage.getItem('resumeData');
      const jobDescriptionData = sessionStorage.getItem('jobDescription');
      
      console.log('manualResumeData exists:', !!sessionStorage.getItem('manualResumeData'));
      console.log('parsedResumeData exists:', !!sessionStorage.getItem('parsedResumeData'));
      console.log('jobDescription exists:', !!sessionStorage.getItem('jobDescription'));
      console.log('resumeData found:', !!resumeData);
      console.log('jobDescriptionData found:', !!jobDescriptionData);
      
      if (!resumeData) {
        console.error('Resume data is missing from sessionStorage');
        throw new Error('Missing resume data - no manualResumeData or parsedResumeData found');
      }
      
      if (!jobDescriptionData) {
        console.error('Job description is missing from sessionStorage');
        throw new Error('Missing job description');
      }
      
      // Parse job description - it's stored as JSON object with description field
      let jobDescription: string;
      try {
        const jobDataObject = JSON.parse(jobDescriptionData);
        jobDescription = jobDataObject.description || jobDataObject;
      } catch {
        // If parsing fails, treat as plain string
        jobDescription = jobDescriptionData;
      }
      
      console.log('Resume data for gap analysis:', JSON.stringify(JSON.parse(resumeData), null, 2));
      console.log('Job description for gap analysis:', jobDescription);
      
      // Run gap analysis first
      const gapPayload = {
        resume_data: JSON.parse(resumeData),
        job_description: jobDescription,
        session_id: sessionId
      };
      
      console.log('=== GAP ANALYSIS REQUEST ===');
      console.log('Payload:', JSON.stringify(gapPayload, null, 2));
      console.log('API Base URL:', process.env.REACT_APP_API_BASE_URL || 'http://localhost:8000/api/v1');
      console.log('Full endpoint URL:', `${process.env.REACT_APP_API_BASE_URL || 'http://localhost:8000/api/v1'}/questionnaire/analyze-gaps`);
      
      const gapAnalysisResult = await apiService.identifyGaps(gapPayload);
      
      console.log('Gap analysis result:', JSON.stringify(gapAnalysisResult, null, 2));
      
      // Then get the generated questionnaire
      const questionnaireResult = await apiService.getQuestionnaire(sessionId);
      
      return {
        gapAnalysis: gapAnalysisResult,
        questionnaire: questionnaireResult
      };
    },
    enabled: !!sessionId,
    retry: 1
  });

  // Load saved responses
  useEffect(() => {
    const savedResponses = sessionStorage.getItem('questionnaireResponses');
    if (savedResponses) {
      setResponses(JSON.parse(savedResponses));
    }
  }, []);

  // Extract questions from questionnaire data
  const allQuestions: QuestionnaireQuestion[] = React.useMemo(() => {
    if (!questionnaireData?.questionnaire?.questionnaire) {
      return [];
    }

    // Use the flattened questions array directly from backend
    const questions = questionnaireData.questionnaire.questionnaire.questions || [];
    
    return questions.map((q: any) => ({
      id: q.id,
      category: q.category as QuestionCategory,
      type: q.type as QuestionType,
      question: q.question,
      description: q.description,
      required: q.required,
      examples: q.examples || [],
      options: q.options
    }));
  }, [questionnaireData]);

  // Dynamic categories based on actual sections  
  const categories = React.useMemo(() => {
    if (!questionnaireData?.questionnaire?.questionnaire) {
      return [];
    }

    const sections = questionnaireData.questionnaire.questionnaire.sections || [];
    return sections.map((section: any, index: number) => ({
      id: section.section_id,
      label: section.title,
      icon: ['🔧', '💼', '🎓', '🏆', '🎯'][index % 5] // Rotate through icons
    }));
  }, [questionnaireData]);

  const questionsByCategory = React.useMemo(() => {
    if (!questionnaireData?.questionnaire?.questionnaire) {
      return {};
    }

    const sections = questionnaireData.questionnaire.questionnaire.sections || [];
    const categorized: Record<string, QuestionnaireQuestion[]> = {};

    sections.forEach((section: any) => {
      categorized[section.section_id] = section.questions.map((q: any) => ({
        id: q.id,
        category: section.title,
        type: q.type as QuestionType,
        question: q.question,
        description: q.description,
        required: q.required,
        examples: q.examples || [],
        options: q.options
      }));
    });

    return categorized;
  }, [questionnaireData]);

  const currentCategory = categories[currentTab] || { id: '', label: '', icon: '' };
  const currentQuestions = currentCategory.id ? (questionsByCategory[currentCategory.id] || []) : [];

  const submitMutation = useMutation({
    mutationFn: (responses: QuestionnaireResponse[]) =>
      apiService.submitQuestionnaireResponse(sessionId, { responses }),
    onSuccess: () => {
      navigate('/results');
    },
    onError: (error: any) => {
      console.error('Failed to submit questionnaire:', error);
    },
  });

  const handleResponseChange = (questionId: string, value: any) => {
    const newResponse: QuestionnaireResponse = {
      question_id: questionId,
      value,
      confidence_level: 5, // Default confidence
    };

    setResponses(prev => ({
      ...prev,
      [questionId]: newResponse,
    }));

    // Save to session storage
    sessionStorage.setItem('questionnaireResponses', JSON.stringify({
      ...responses,
      [questionId]: newResponse,
    }));

    validateCurrentCategory();
  };

  const validateCurrentCategory = () => {
    const errors: Record<string, string> = {};
    const touched: Record<string, boolean> = {};

    currentQuestions.forEach(question => {
      const response = responses[question.id];
      touched[question.id] = true;

      if (question.required && (!response || !response.value || 
          (Array.isArray(response.value) && response.value.length === 0))) {
        errors[question.id] = 'This field is required';
      }

      if (question.validation?.min_length && response?.value &&
          response.value.toString().length < question.validation.min_length) {
        errors[question.id] = `Minimum ${question.validation.min_length} characters required`;
      }
    });

    const isValid = Object.keys(errors).length === 0;
    setValidation({ isValid, errors, touched });
  };

  const getCompletedSteps = () => {
    if (!categories.length) return [];
    return categories.map((_: any, index: number) => index + 1).filter((stepIndex: number) => {
      const categoryQuestions = questionsByCategory[categories[stepIndex - 1]?.id] || [];
      return categoryQuestions.every(question => {
        if (!question.required) return true;
        const response = responses[question.id];
        return response && response.value && (
          !Array.isArray(response.value) || response.value.length > 0
        );
      });
    });
  };

  const getProgressPercentage = () => {
    const totalQuestions = allQuestions.length;
    if (totalQuestions === 0) return 0;
    
    const answeredQuestions = Object.keys(responses).filter(id => {
      const response = responses[id];
      return response && response.value && (
        !Array.isArray(response.value) || response.value.length > 0
      );
    }).length;
    
    return (answeredQuestions / totalQuestions) * 100;
  };

  const handleNext = () => {
    if (currentTab < categories.length - 1) {
      setCurrentTab(currentTab + 1);
    }
  };

  const handlePrevious = () => {
    if (currentTab > 0) {
      setCurrentTab(currentTab - 1);
    }
  };

  const handleSubmit = () => {
    const responsesArray = Object.values(responses);
    submitMutation.mutate(responsesArray);
  };

  const handleSaveProgress = () => {
    setSaveDialogOpen(true);
    setTimeout(() => setSaveDialogOpen(false), 2000);
  };

  const isLastCategory = currentTab === categories.length - 1;
  const completedSteps = getCompletedSteps();
  const canProceed = validation.isValid || !isLastCategory;

  // Show loading state
  if (questionnaireLoading) {
    return (
      <Box>
        <Typography variant="h3" gutterBottom>
          Analyzing Your Profile
        </Typography>
        <Typography variant="body1" color="text.secondary" paragraph>
          We're analyzing your resume against the job requirements to create personalized questions...
        </Typography>
        <LinearProgress />
        <Box sx={{ mt: 2 }}>
          <Typography variant="body2" color="text.secondary">
            This may take up to 30 seconds as our AI identifies gaps and generates tailored questions.
          </Typography>
        </Box>
      </Box>
    );
  }

  // Show error state
  if (questionnaireError) {
    // Debug info to show what's actually in sessionStorage
    const debugInfo = {
      manualResumeData: !!sessionStorage.getItem('manualResumeData'),
      parsedResumeData: !!sessionStorage.getItem('parsedResumeData'),
      resumeData: !!sessionStorage.getItem('resumeData'),
      jobDescription: !!sessionStorage.getItem('jobDescription'),
      allKeys: Object.keys(sessionStorage)
    };
    
    return (
      <Box>
        <Typography variant="h3" gutterBottom>
          Gap Analysis Questionnaire
        </Typography>
        <Alert severity="error" sx={{ mb: 3 }}>
          <Typography variant="h6">Unable to generate questionnaire</Typography>
          <Typography>
            {questionnaireError.message}
          </Typography>
        </Alert>
        
        <Alert severity="info" sx={{ mb: 3 }}>
          <Typography variant="h6">Debug Information</Typography>
          <Typography component="pre" sx={{ fontSize: '12px', mt: 1 }}>
            {JSON.stringify(debugInfo, null, 2)}
          </Typography>
        </Alert>
        
        <Button 
          variant="outlined" 
          onClick={() => navigate('/templates')}
          startIcon={<BackIcon />}
          sx={{ mr: 2 }}
        >
          Back to Templates
        </Button>
        
        <Button 
          variant="outlined" 
          onClick={() => navigate('/manual-entry')}
        >
          Back to Manual Entry
        </Button>
      </Box>
    );
  }

  // Show empty state if no questions
  if (!categories.length || !allQuestions.length) {
    return (
      <Box>
        <Typography variant="h3" gutterBottom>
          Gap Analysis Complete
        </Typography>
        <Alert severity="success" sx={{ mb: 3 }}>
          <Typography variant="h6">Excellent Match!</Typography>
          <Typography>
            Our analysis shows you're an excellent fit for this role. No additional questions needed.
          </Typography>
        </Alert>
        <Button 
          variant="contained" 
          onClick={() => navigate('/results')}
          size="large"
        >
          Continue to Resume Generation
        </Button>
      </Box>
    );
  }

  return (
    <Box>
      <Typography variant="h3" gutterBottom>
        Gap Analysis Questionnaire
      </Typography>
      <Typography variant="body1" color="text.secondary" paragraph>
        Based on your resume and the job requirements, we've identified some areas where additional 
        information would help create the perfect tailored resume.
      </Typography>
      
      {questionnaireData?.gapAnalysis && (
        <Alert severity="info" sx={{ mb: 3 }}>
          <Typography variant="body2">
            <strong>Analysis Summary:</strong> We found {questionnaireData.gapAnalysis.gap_analysis?.analysis_summary?.total_gaps || 0} areas 
            where targeted questions can help strengthen your application.
            {questionnaireData.gapAnalysis.gap_analysis?.analysis_summary?.critical_gaps > 0 && (
              <> Including {questionnaireData.gapAnalysis.gap_analysis.analysis_summary.critical_gaps} critical gap{questionnaireData.gapAnalysis.gap_analysis.analysis_summary.critical_gaps > 1 ? 's' : ''}.</>
            )}
          </Typography>
        </Alert>
      )}

      <ProgressIndicator
        currentStep={currentTab + 1}
        totalSteps={categories.length}
        stepLabels={categories.map((cat: any) => cat.label || '')}
        completedSteps={completedSteps}
        variant="stepper"
      />

      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
            <Typography variant="h5">
              {currentCategory.icon} {currentCategory.label}
            </Typography>
            <Chip
              label={`${Math.round(getProgressPercentage())}% Complete`}
              color="primary"
              variant="outlined"
            />
          </Box>
          <LinearProgress
            variant="determinate"
            value={getProgressPercentage()}
            sx={{ mb: 2, height: 8, borderRadius: 4 }}
          />
        </CardContent>
      </Card>

      {currentQuestions.map((question) => (
        <QuestionCard
          key={question.id}
          question={question}
          response={responses[question.id]}
          onResponseChange={handleResponseChange}
          error={validation.errors[question.id]}
        />
      ))}

      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Alert severity="info">
            <Typography variant="body2">
              <strong>Tips for better results:</strong>
              <br />
              • Be specific and use quantifiable metrics where possible
              <br />
              • Focus on achievements that align with the job requirements
              <br />
              • Include relevant keywords from the job description
              <br />
              • Your responses will be used to enhance your resume content
            </Typography>
          </Alert>
        </CardContent>
      </Card>

      <Divider sx={{ my: 4 }} />

      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Box>
          <Button
            variant="outlined"
            size="large"
            startIcon={<BackIcon />}
            onClick={() => navigate('/templates')}
          >
            Back to Templates
          </Button>
        </Box>

        <Box sx={{ display: 'flex', gap: 2 }}>
          <Button
            variant="outlined"
            startIcon={<SaveIcon />}
            onClick={handleSaveProgress}
          >
            Save Progress
          </Button>

          {currentTab > 0 && (
            <Button
              variant="outlined"
              onClick={handlePrevious}
            >
              Previous
            </Button>
          )}

          {!isLastCategory ? (
            <Button
              variant="contained"
              endIcon={<NextIcon />}
              onClick={handleNext}
              disabled={!canProceed}
            >
              Next Section
            </Button>
          ) : (
            <Button
              variant="contained"
              size="large"
              endIcon={<CompletedIcon />}
              onClick={handleSubmit}
              disabled={submitMutation.isPending || Object.keys(responses).length === 0}
            >
              {submitMutation.isPending ? 'Generating...' : 'Generate Resume'}
            </Button>
          )}
        </Box>
      </Box>

      <Dialog open={saveDialogOpen} onClose={() => setSaveDialogOpen(false)}>
        <DialogContent>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
            <CompletedIcon color="success" />
            <Typography>Progress saved successfully!</Typography>
          </Box>
        </DialogContent>
      </Dialog>
    </Box>
  );
};

export default Questionnaire;