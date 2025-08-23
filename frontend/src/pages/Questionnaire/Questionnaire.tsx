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

  // Load saved responses
  useEffect(() => {
    const savedResponses = sessionStorage.getItem('questionnaireResponses');
    if (savedResponses) {
      setResponses(JSON.parse(savedResponses));
    }
  }, []);

  // Mock questionnaire data - in real app, this would come from the API
  const mockQuestions: QuestionnaireQuestion[] = [
    // Experience Questions
    {
      id: 'exp_1',
      category: QuestionCategory.EXPERIENCE,
      type: QuestionType.TEXTAREA,
      question: 'Describe your most significant professional achievement',
      description: 'Focus on quantifiable results and impact you made in your role.',
      required: true,
      examples: [
        'Increased sales by 25% through implementing new customer relationship strategies',
        'Led a team of 8 developers to deliver a critical project 2 weeks ahead of schedule',
        'Reduced operational costs by $50k annually by optimizing workflow processes'
      ],
    },
    {
      id: 'exp_2',
      category: QuestionCategory.EXPERIENCE,
      type: QuestionType.MULTISELECT,
      question: 'Which leadership activities have you been involved in?',
      description: 'Select all that apply to your experience.',
      required: false,
      options: [
        'Team management',
        'Project leadership',
        'Mentoring junior staff',
        'Cross-functional collaboration',
        'Client relationship management',
        'Process improvement initiatives',
        'Training and development',
        'Strategic planning'
      ],
    },
    
    // Skills Questions
    {
      id: 'skills_1',
      category: QuestionCategory.SKILLS,
      type: QuestionType.TEXTAREA,
      question: 'What specific skills or technologies do you want to highlight for this role?',
      description: 'List technical and soft skills most relevant to the job description.',
      required: true,
      examples: [
        'Python, machine learning, data analysis, SQL, AWS',
        'Project management, Agile methodologies, team leadership, stakeholder communication',
        'JavaScript, React, Node.js, database design, API development'
      ],
    },
    {
      id: 'skills_2',
      category: QuestionCategory.SKILLS,
      type: QuestionType.RATING,
      question: 'How would you rate your overall fit for this position?',
      description: 'Consider your skills, experience, and qualifications.',
      required: true,
    },
    
    // Achievements Questions
    {
      id: 'achievements_1',
      category: QuestionCategory.ACHIEVEMENTS,
      type: QuestionType.TEXTAREA,
      question: 'Describe any awards, recognitions, or certifications relevant to this role',
      description: 'Include professional certifications, industry awards, or internal recognition.',
      required: false,
      examples: [
        'AWS Certified Solutions Architect, Employee of the Year 2023',
        'PMP Certification, Led team that won Innovation Award',
        'Published research paper in IEEE, Patent holder for process improvement'
      ],
    },
    {
      id: 'achievements_2',
      category: QuestionCategory.ACHIEVEMENTS,
      type: QuestionType.TEXT,
      question: 'What is your proudest professional accomplishment?',
      description: 'One sentence that captures your biggest career highlight.',
      required: false,
      examples: [
        'Successfully launched a product that generated $2M in first-year revenue',
        'Built and scaled a development team from 3 to 15 members',
        'Implemented security protocols that prevented $500K in potential losses'
      ],
    },
    
    // Career Goals Questions
    {
      id: 'goals_1',
      category: QuestionCategory.CAREER_GOALS,
      type: QuestionType.TEXTAREA,
      question: 'Why are you interested in this specific role and company?',
      description: 'Explain your motivation and how this aligns with your career goals.',
      required: true,
      examples: [
        'I am excited about the opportunity to lead data science initiatives at a company known for innovation',
        'This role combines my passion for product development with my experience in user experience design',
        'The company\'s mission to improve healthcare outcomes aligns with my values and experience'
      ],
    },
    {
      id: 'goals_2',
      category: QuestionCategory.CAREER_GOALS,
      type: QuestionType.SELECT,
      question: 'What is your primary career objective for the next 2-3 years?',
      required: true,
      options: [
        'Advance to senior leadership role',
        'Develop deep technical expertise',
        'Transition to new industry or function',
        'Build and lead high-performing teams',
        'Launch new products or services',
        'Expand into international markets'
      ],
    },
    
    // Preferences Questions
    {
      id: 'pref_1',
      category: QuestionCategory.PREFERENCES,
      type: QuestionType.BOOLEAN,
      question: 'Would you like to emphasize remote work experience?',
      description: 'Highlight your ability to work effectively in remote or hybrid environments.',
      required: false,
    },
    {
      id: 'pref_2',
      category: QuestionCategory.PREFERENCES,
      type: QuestionType.MULTISELECT,
      question: 'Which aspects of your background should we highlight most?',
      description: 'Choose the top 3-4 areas you want to emphasize.',
      required: true,
      options: [
        'Technical skills and expertise',
        'Leadership and management',
        'Problem-solving abilities',
        'Communication and collaboration',
        'Innovation and creativity',
        'Results and achievements',
        'Industry knowledge',
        'Customer focus'
      ],
    },
  ];

  const categories = [
    { id: QuestionCategory.EXPERIENCE, label: 'Experience', icon: '💼' },
    { id: QuestionCategory.SKILLS, label: 'Skills', icon: '🔧' },
    { id: QuestionCategory.ACHIEVEMENTS, label: 'Achievements', icon: '🏆' },
    { id: QuestionCategory.CAREER_GOALS, label: 'Career Goals', icon: '🎯' },
    { id: QuestionCategory.PREFERENCES, label: 'Preferences', icon: '⚙️' },
  ];

  const questionsByCategory = mockQuestions.reduce((acc, question) => {
    if (!acc[question.category]) {
      acc[question.category] = [];
    }
    acc[question.category].push(question);
    return acc;
  }, {} as Record<QuestionCategory, QuestionnaireQuestion[]>);

  const currentCategory = categories[currentTab];
  const currentQuestions = questionsByCategory[currentCategory.id] || [];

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
    return categories.map((_, index) => index + 1).filter(stepIndex => {
      const categoryQuestions = questionsByCategory[categories[stepIndex - 1].id] || [];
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
    const totalQuestions = mockQuestions.length;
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

  return (
    <Box>
      <Typography variant="h3" gutterBottom>
        Gap Analysis Questionnaire
      </Typography>
      <Typography variant="body1" color="text.secondary" paragraph>
        Help us understand your experience and goals to create the perfect tailored resume.
        Answer these questions to highlight your strengths and address any potential gaps.
      </Typography>

      <ProgressIndicator
        currentStep={currentTab + 1}
        totalSteps={categories.length}
        stepLabels={categories.map(cat => cat.label)}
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