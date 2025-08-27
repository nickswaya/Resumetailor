import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box,
  Container,
  Typography,
  Button,
  TextField,
  Paper,
  Stepper,
  Step,
  StepLabel,
  Grid,
  IconButton,
  Alert,
  Chip,
  FormControlLabel,
  Checkbox,
  Card,
  CardContent,
  LinearProgress,
  Divider,
} from '@mui/material';
import {
  Add as AddIcon,
  Delete as DeleteIcon,
  Save as SaveIcon,
  ArrowBack,
  ArrowForward,
  CheckCircle,
  Edit as EditIcon,
} from '@mui/icons-material';

interface WorkExperience {
  company: string;
  position: string;
  location: string;
  startDate: string;
  endDate: string;
  isCurrent: boolean;
  responsibilities: string[];
  technologies: string[];
  achievements: string[];
}

interface Education {
  institution: string;
  degree: string;
  fieldOfStudy: string;
  startDate: string;
  endDate: string;
  isCurrent: boolean;
  gpa?: string;
  honors: string[];
  relevantCoursework: string[];
}

const steps = [
  'Basic Information',
  'Work Experience',
  'Education',
  'Skills & Summary',
  'Review & Submit',
];

const ManualEntry: React.FC = () => {
  const navigate = useNavigate();
  const [activeStep, setActiveStep] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Basic Info State
  const [basicInfo, setBasicInfo] = useState({
    name: '',
    email: '',
    phone: '',
    location: '',
    linkedin: '',
    github: '',
    website: '',
  });

  // Work Experience State
  const [workExperiences, setWorkExperiences] = useState<WorkExperience[]>([
    {
      company: '',
      position: '',
      location: '',
      startDate: '',
      endDate: '',
      isCurrent: false,
      responsibilities: [''],
      technologies: [],
      achievements: [''],
    },
  ]);

  // Education State
  const [education, setEducation] = useState<Education[]>([
    {
      institution: '',
      degree: '',
      fieldOfStudy: '',
      startDate: '',
      endDate: '',
      isCurrent: false,
      gpa: '',
      honors: [],
      relevantCoursework: [],
    },
  ]);

  // Skills & Summary State
  const [summary, setSummary] = useState('');
  const [skills, setSkills] = useState<string[]>([]);
  const [skillInput, setSkillInput] = useState('');

  const handleNext = () => {
    setActiveStep((prevStep) => prevStep + 1);
  };

  const handleBack = () => {
    setActiveStep((prevStep) => prevStep - 1);
  };

  const addWorkExperience = () => {
    setWorkExperiences([
      ...workExperiences,
      {
        company: '',
        position: '',
        location: '',
        startDate: '',
        endDate: '',
        isCurrent: false,
        responsibilities: [''],
        technologies: [],
        achievements: [''],
      },
    ]);
  };

  const removeWorkExperience = (index: number) => {
    setWorkExperiences(workExperiences.filter((_, i) => i !== index));
  };

  const updateWorkExperience = (index: number, field: keyof WorkExperience, value: any) => {
    const updated = [...workExperiences];
    (updated[index] as any)[field] = value;
    setWorkExperiences(updated);
  };

  const addResponsibility = (expIndex: number) => {
    const updated = [...workExperiences];
    updated[expIndex].responsibilities.push('');
    setWorkExperiences(updated);
  };

  const updateResponsibility = (expIndex: number, respIndex: number, value: string) => {
    const updated = [...workExperiences];
    updated[expIndex].responsibilities[respIndex] = value;
    setWorkExperiences(updated);
  };

  const removeResponsibility = (expIndex: number, respIndex: number) => {
    const updated = [...workExperiences];
    updated[expIndex].responsibilities = updated[expIndex].responsibilities.filter(
      (_, i) => i !== respIndex
    );
    setWorkExperiences(updated);
  };

  const addSkill = () => {
    if (skillInput.trim() && !skills.includes(skillInput.trim())) {
      setSkills([...skills, skillInput.trim()]);
      setSkillInput('');
    }
  };

  const removeSkill = (skill: string) => {
    setSkills(skills.filter((s) => s !== skill));
  };

  const handleSubmit = async () => {
    setLoading(true);
    setError(null);

    try {
      // Transform data to backend format
      const resumeData = {
        name: basicInfo.name,
        email: basicInfo.email,
        phone: basicInfo.phone,
        location: basicInfo.location,
        linkedin: basicInfo.linkedin,
        github: basicInfo.github,
        website: basicInfo.website,
        summary,
        work_experience: workExperiences.map((exp) => ({
          company: exp.company,
          position: exp.position,
          location: exp.location,
          date_range: {
            start_date: exp.startDate,
            end_date: exp.isCurrent ? null : exp.endDate,
            is_current: exp.isCurrent,
          },
          responsibilities: exp.responsibilities.filter((r) => r.trim()),
          technologies: exp.technologies,
          achievements: exp.achievements.filter((a) => a.trim()),
        })),
        education: education.map((edu) => ({
          institution: edu.institution,
          degree: edu.degree,
          field_of_study: edu.fieldOfStudy,
          date_range: {
            start_date: edu.startDate,
            end_date: edu.isCurrent ? null : edu.endDate,
            is_current: edu.isCurrent,
          },
          gpa: edu.gpa ? parseFloat(edu.gpa) : null,
          honors: edu.honors,
          relevant_coursework: edu.relevantCoursework,
        })),
        skills,
        certifications: [],
        projects: [],
        awards: [],
        languages: [],
        volunteer_experience: [],
        publications: [],
      };

      console.log('Sending resume data:', JSON.stringify(resumeData, null, 2));

      const response = await fetch('http://localhost:8000/api/v1/manual-entry/submit', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(resumeData),
      });

      if (!response.ok) {
        const errorData = await response.json();
        console.error('Validation error:', errorData);
        
        if (response.status === 422 && errorData.detail) {
          // Format validation errors for user
          const validationErrors = errorData.detail.map((err: any) => 
            `${err.loc?.join('.')} - ${err.msg}`
          ).join('\n');
          throw new Error(`Validation errors:\n${validationErrors}`);
        }
        
        throw new Error(errorData.message || 'Failed to submit resume data');
      }

      const result = await response.json();
      
      console.log('=== MANUAL ENTRY SUBMISSION ===');
      console.log('API Response:', result);
      console.log('Resume data to store:', JSON.stringify(result.data, null, 2));
      
      // Store the resume data in session storage for next steps
      sessionStorage.setItem('manualResumeData', JSON.stringify(result.data));
      sessionStorage.setItem('dataSource', 'manual');
      
      console.log('Data stored in sessionStorage');
      console.log('manualResumeData key exists:', !!sessionStorage.getItem('manualResumeData'));
      
      // Navigate to job description page
      navigate('/job-description');
    } catch (err: any) {
      setError(err.message || 'An error occurred while submitting your data');
      setLoading(false);
    }
  };

  const renderBasicInfo = () => (
    <Box>
      <Typography variant="h5" gutterBottom>
        Basic Information
      </Typography>
      <Grid container spacing={3}>
        <Grid size={{ xs: 12, md: 6 }}>
          <TextField
            fullWidth
            label="Full Name"
            required
            value={basicInfo.name}
            onChange={(e) => setBasicInfo({ ...basicInfo, name: e.target.value })}
          />
        </Grid>
        <Grid size={{ xs: 12, md: 6 }}>
          <TextField
            fullWidth
            label="Email"
            type="email"
            required
            value={basicInfo.email}
            onChange={(e) => setBasicInfo({ ...basicInfo, email: e.target.value })}
          />
        </Grid>
        <Grid size={{ xs: 12, md: 6 }}>
          <TextField
            fullWidth
            label="Phone"
            value={basicInfo.phone}
            onChange={(e) => setBasicInfo({ ...basicInfo, phone: e.target.value })}
          />
        </Grid>
        <Grid size={{ xs: 12, md: 6 }}>
          <TextField
            fullWidth
            label="Location (City, State)"
            value={basicInfo.location}
            onChange={(e) => setBasicInfo({ ...basicInfo, location: e.target.value })}
          />
        </Grid>
        <Grid size={{ xs: 12, md: 6 }}>
          <TextField
            fullWidth
            label="LinkedIn URL"
            value={basicInfo.linkedin}
            onChange={(e) => setBasicInfo({ ...basicInfo, linkedin: e.target.value })}
          />
        </Grid>
        <Grid size={{ xs: 12, md: 6 }}>
          <TextField
            fullWidth
            label="GitHub URL"
            value={basicInfo.github}
            onChange={(e) => setBasicInfo({ ...basicInfo, github: e.target.value })}
          />
        </Grid>
        <Grid size={12}>
          <TextField
            fullWidth
            label="Personal Website"
            value={basicInfo.website}
            onChange={(e) => setBasicInfo({ ...basicInfo, website: e.target.value })}
          />
        </Grid>
      </Grid>
    </Box>
  );

  const renderWorkExperience = () => (
    <Box>
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={2}>
        <Typography variant="h5">Work Experience</Typography>
        <Button startIcon={<AddIcon />} onClick={addWorkExperience}>
          Add Experience
        </Button>
      </Box>

      {workExperiences.map((exp, expIndex) => (
        <Card key={expIndex} sx={{ mb: 3 }}>
          <CardContent>
            <Box display="flex" justifyContent="space-between" alignItems="center" mb={2}>
              <Typography variant="h6">Position {expIndex + 1}</Typography>
              {workExperiences.length > 1 && (
                <IconButton onClick={() => removeWorkExperience(expIndex)} color="error">
                  <DeleteIcon />
                </IconButton>
              )}
            </Box>

            <Grid container spacing={2}>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  fullWidth
                  label="Company"
                  required
                  value={exp.company}
                  onChange={(e) => updateWorkExperience(expIndex, 'company', e.target.value)}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  fullWidth
                  label="Position/Title"
                  required
                  value={exp.position}
                  onChange={(e) => updateWorkExperience(expIndex, 'position', e.target.value)}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  fullWidth
                  label="Location"
                  value={exp.location}
                  onChange={(e) => updateWorkExperience(expIndex, 'location', e.target.value)}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 3 }}>
                <TextField
                  fullWidth
                  label="Start Date"
                  placeholder="e.g., January 2022"
                  value={exp.startDate}
                  onChange={(e) => updateWorkExperience(expIndex, 'startDate', e.target.value)}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 3 }}>
                <TextField
                  fullWidth
                  label="End Date"
                  placeholder="e.g., December 2023"
                  disabled={exp.isCurrent}
                  value={exp.endDate}
                  onChange={(e) => updateWorkExperience(expIndex, 'endDate', e.target.value)}
                />
              </Grid>
              <Grid size={12}>
                <FormControlLabel
                  control={
                    <Checkbox
                      checked={exp.isCurrent}
                      onChange={(e) =>
                        updateWorkExperience(expIndex, 'isCurrent', e.target.checked)
                      }
                    />
                  }
                  label="Currently working here"
                />
              </Grid>

              <Grid size={12}>
                <Divider sx={{ my: 1 }} />
                <Typography variant="subtitle1" gutterBottom sx={{ mt: 2 }}>
                  Responsibilities & Achievements
                </Typography>
                {exp.responsibilities.map((resp, respIndex) => (
                  <Box key={respIndex} display="flex" alignItems="center" mb={1}>
                    <TextField
                      fullWidth
                      multiline
                      rows={2}
                      placeholder="Describe a key responsibility or achievement..."
                      value={resp}
                      onChange={(e) =>
                        updateResponsibility(expIndex, respIndex, e.target.value)
                      }
                    />
                    {exp.responsibilities.length > 1 && (
                      <IconButton
                        onClick={() => removeResponsibility(expIndex, respIndex)}
                        color="error"
                      >
                        <DeleteIcon />
                      </IconButton>
                    )}
                  </Box>
                ))}
                <Button
                  startIcon={<AddIcon />}
                  onClick={() => addResponsibility(expIndex)}
                  size="small"
                >
                  Add Responsibility
                </Button>
              </Grid>

              <Grid size={12}>
                <TextField
                  fullWidth
                  label="Technologies Used"
                  placeholder="e.g., Python, SQL, AWS (comma-separated)"
                  value={exp.technologies.join(', ')}
                  onChange={(e) =>
                    updateWorkExperience(
                      expIndex,
                      'technologies',
                      e.target.value.split(',').map((t) => t.trim()).filter(Boolean)
                    )
                  }
                  helperText="Separate technologies with commas"
                />
              </Grid>
            </Grid>
          </CardContent>
        </Card>
      ))}
    </Box>
  );

  const renderEducation = () => (
    <Box>
      <Typography variant="h5" gutterBottom>
        Education
      </Typography>
      {education.map((edu, index) => (
        <Card key={index} sx={{ mb: 3 }}>
          <CardContent>
            <Grid container spacing={2}>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  fullWidth
                  label="Institution"
                  required
                  value={edu.institution}
                  onChange={(e) => {
                    const updated = [...education];
                    updated[index].institution = e.target.value;
                    setEducation(updated);
                  }}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 3 }}>
                <TextField
                  fullWidth
                  label="Degree"
                  placeholder="e.g., Bachelor of Science"
                  value={edu.degree}
                  onChange={(e) => {
                    const updated = [...education];
                    updated[index].degree = e.target.value;
                    setEducation(updated);
                  }}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 3 }}>
                <TextField
                  fullWidth
                  label="Field of Study"
                  placeholder="e.g., Computer Science"
                  value={edu.fieldOfStudy}
                  onChange={(e) => {
                    const updated = [...education];
                    updated[index].fieldOfStudy = e.target.value;
                    setEducation(updated);
                  }}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 3 }}>
                <TextField
                  fullWidth
                  label="Start Date"
                  placeholder="e.g., September 2018"
                  value={edu.startDate}
                  onChange={(e) => {
                    const updated = [...education];
                    updated[index].startDate = e.target.value;
                    setEducation(updated);
                  }}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 3 }}>
                <TextField
                  fullWidth
                  label="End Date"
                  placeholder="e.g., May 2022"
                  disabled={edu.isCurrent}
                  value={edu.endDate}
                  onChange={(e) => {
                    const updated = [...education];
                    updated[index].endDate = e.target.value;
                    setEducation(updated);
                  }}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 3 }}>
                <TextField
                  fullWidth
                  label="GPA (optional)"
                  placeholder="e.g., 3.8"
                  value={edu.gpa}
                  onChange={(e) => {
                    const updated = [...education];
                    updated[index].gpa = e.target.value;
                    setEducation(updated);
                  }}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 3 }}>
                <FormControlLabel
                  control={
                    <Checkbox
                      checked={edu.isCurrent}
                      onChange={(e) => {
                        const updated = [...education];
                        updated[index].isCurrent = e.target.checked;
                        setEducation(updated);
                      }}
                    />
                  }
                  label="Currently enrolled"
                />
              </Grid>
            </Grid>
          </CardContent>
        </Card>
      ))}
      <Button
        startIcon={<AddIcon />}
        onClick={() =>
          setEducation([
            ...education,
            {
              institution: '',
              degree: '',
              fieldOfStudy: '',
              startDate: '',
              endDate: '',
              isCurrent: false,
              gpa: '',
              honors: [],
              relevantCoursework: [],
            },
          ])
        }
      >
        Add Education
      </Button>
    </Box>
  );

  const renderSkillsSummary = () => (
    <Box>
      <Typography variant="h5" gutterBottom>
        Professional Summary
      </Typography>
      <TextField
        fullWidth
        multiline
        rows={4}
        label="Professional Summary"
        placeholder="Write a brief 2-3 sentence summary about your professional background and career objectives..."
        value={summary}
        onChange={(e) => setSummary(e.target.value)}
        sx={{ mb: 4 }}
      />

      <Typography variant="h5" gutterBottom>
        Skills
      </Typography>
      <Box mb={2}>
        <Box display="flex" gap={1} mb={2}>
          <TextField
            fullWidth
            label="Add a skill"
            placeholder="e.g., Python, Project Management, Data Analysis"
            value={skillInput}
            onChange={(e) => setSkillInput(e.target.value)}
            onKeyPress={(e) => {
              if (e.key === 'Enter') {
                addSkill();
              }
            }}
          />
          <Button variant="contained" onClick={addSkill} startIcon={<AddIcon />}>
            Add
          </Button>
        </Box>
        <Box display="flex" flexWrap="wrap" gap={1}>
          {skills.map((skill) => (
            <Chip
              key={skill}
              label={skill}
              onDelete={() => removeSkill(skill)}
              color="primary"
              variant="outlined"
            />
          ))}
        </Box>
      </Box>
    </Box>
  );

  const renderReview = () => (
    <Box>
      <Typography variant="h5" gutterBottom>
        Review Your Information
      </Typography>
      <Alert severity="info" sx={{ mb: 3 }}>
        Please review all your information before submitting. You can go back to any section to make changes.
      </Alert>

      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" gutterBottom>
          <CheckCircle color="success" sx={{ mr: 1, verticalAlign: 'middle' }} />
          Basic Information
        </Typography>
        <Typography>Name: {basicInfo.name}</Typography>
        <Typography>Email: {basicInfo.email}</Typography>
        <Typography>Phone: {basicInfo.phone}</Typography>
        {basicInfo.location && <Typography>Location: {basicInfo.location}</Typography>}
      </Paper>

      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" gutterBottom>
          <CheckCircle color="success" sx={{ mr: 1, verticalAlign: 'middle' }} />
          Work Experience
        </Typography>
        {workExperiences.map((exp, index) => (
          <Box key={index} mb={2}>
            <Typography variant="subtitle1">
              {exp.position} at {exp.company}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {exp.startDate} - {exp.isCurrent ? 'Present' : exp.endDate}
            </Typography>
            <Typography variant="body2">
              {exp.responsibilities.filter(r => r.trim()).length} responsibilities listed
            </Typography>
          </Box>
        ))}
      </Paper>

      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" gutterBottom>
          <CheckCircle color="success" sx={{ mr: 1, verticalAlign: 'middle' }} />
          Skills ({skills.length})
        </Typography>
        <Box display="flex" flexWrap="wrap" gap={1}>
          {skills.map((skill) => (
            <Chip key={skill} label={skill} size="small" />
          ))}
        </Box>
      </Paper>
    </Box>
  );

  const getStepContent = (step: number) => {
    switch (step) {
      case 0:
        return renderBasicInfo();
      case 1:
        return renderWorkExperience();
      case 2:
        return renderEducation();
      case 3:
        return renderSkillsSummary();
      case 4:
        return renderReview();
      default:
        return 'Unknown step';
    }
  };

  return (
    <Container maxWidth="lg">
      <Box sx={{ py: 4 }}>
        <Typography variant="h4" gutterBottom align="center">
          Enter Your Resume Information
        </Typography>
        <Typography variant="body1" color="text.secondary" align="center" sx={{ mb: 4 }}>
          Manually enter your resume details for the most accurate AI analysis
        </Typography>

        <Stepper activeStep={activeStep} sx={{ mb: 4 }}>
          {steps.map((label) => (
            <Step key={label}>
              <StepLabel>{label}</StepLabel>
            </Step>
          ))}
        </Stepper>

        {error && (
          <Alert severity="error" sx={{ mb: 3 }} onClose={() => setError(null)}>
            {error}
          </Alert>
        )}

        <Paper sx={{ p: 3, minHeight: 400 }}>{getStepContent(activeStep)}</Paper>

        <Box sx={{ display: 'flex', justifyContent: 'space-between', mt: 3 }}>
          <Button
            disabled={activeStep === 0}
            onClick={handleBack}
            startIcon={<ArrowBack />}
          >
            Back
          </Button>
          {activeStep === steps.length - 1 ? (
            <Button
              variant="contained"
              onClick={handleSubmit}
              disabled={loading}
              startIcon={loading ? null : <SaveIcon />}
            >
              {loading ? 'Submitting...' : 'Submit & Continue'}
            </Button>
          ) : (
            <Button
              variant="contained"
              onClick={handleNext}
              endIcon={<ArrowForward />}
            >
              Next
            </Button>
          )}
        </Box>

        {loading && <LinearProgress sx={{ mt: 2 }} />}
      </Box>
    </Container>
  );
};

export default ManualEntry;