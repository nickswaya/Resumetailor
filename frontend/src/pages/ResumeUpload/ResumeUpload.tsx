import React, { useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation } from '@tanstack/react-query';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Button,
  Alert,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  List,
  ListItem,
  ListItemText,
  Chip,
  Divider,
} from '@mui/material';
import {
  ArrowForward as NextIcon,
  Visibility as PreviewIcon,
} from '@mui/icons-material';

import FileUpload from '../../components/FileUpload/FileUpload';
import { UploadProgress, UploadStatus, ResumeData } from '../../types';
import apiService from '../../services/api';

// Transform API response to frontend expected format
const transformApiResponseToResumeData = (apiData: any): ResumeData => {
  return {
    personal_info: {
      name: apiData.contact_information?.name || 'Unknown',
      email: apiData.contact_information?.email || '',
      phone: apiData.contact_information?.phone || '',
      location: apiData.contact_information?.address || '',
      linkedin: apiData.contact_information?.linkedin || '',
      github: apiData.contact_information?.github || '',
      website: apiData.contact_information?.website || '',
    },
    experience: apiData.work_experience?.map((exp: any) => ({
      company: exp.company || 'Unknown Company',
      position: exp.position || 'Unknown Position',
      start_date: exp.start_date || '',
      end_date: exp.end_date || '',
      current: exp.is_current || false,
      description: exp.description || '',
      achievements: exp.achievements || [],
    })) || [],
    education: apiData.education?.map((edu: any) => ({
      institution: edu.institution || 'Unknown Institution',
      degree: edu.degree || 'Unknown Degree',
      field_of_study: edu.field_of_study || '',
      start_date: edu.start_date || '',
      end_date: edu.end_date || '',
      gpa: edu.gpa || undefined,
    })) || [],
    skills: apiData.skills?.map((skill: any) => ({
      name: skill.name || skill,
      category: 'technical', // Default category
      proficiency: 'intermediate', // Default proficiency
      years_experience: skill.years_experience || undefined,
    })) || [],
    projects: apiData.projects?.map((project: any) => ({
      name: project.name || 'Unknown Project',
      description: project.description || '',
      technologies: project.technologies || [],
      url: project.url || undefined,
      start_date: project.date_range?.start_date || '',
      end_date: project.date_range?.end_date || '',
    })) || [],
    certifications: apiData.certifications || [],
    summary: apiData.summary || '',
  };
};

const ResumeUpload: React.FC = () => {
  const [uploadProgress, setUploadProgress] = useState<UploadProgress[]>([]);
  const [parsedResumeData, setParsedResumeData] = useState<ResumeData | null>(null);
  const [previewOpen, setPreviewOpen] = useState(false);
  const navigate = useNavigate();

  const uploadMutation = useMutation({
    mutationFn: (file: File) => apiService.uploadResume(file),
    onSuccess: (data) => {
      const transformedData = transformApiResponseToResumeData(data.data);
      setParsedResumeData(transformedData);
      setUploadProgress((prev) =>
        prev.map((progress) =>
          progress.status === UploadStatus.UPLOADING || progress.status === UploadStatus.PROCESSING
            ? { ...progress, status: UploadStatus.SUCCESS, progress: 100 }
            : progress
        )
      );
    },
    onError: (error: any) => {
      setUploadProgress((prev) =>
        prev.map((progress) =>
          progress.status === UploadStatus.UPLOADING || progress.status === UploadStatus.PROCESSING
            ? {
                ...progress,
                status: UploadStatus.ERROR,
                error: error.message || 'Upload failed',
              }
            : progress
        )
      );
    },
  });

  const handleFileSelect = useCallback((file: File) => {
    const newProgress: UploadProgress = {
      file,
      progress: 0,
      status: UploadStatus.UPLOADING,
    };

    setUploadProgress([newProgress]);

    // Simulate upload progress
    const progressInterval = setInterval(() => {
      setUploadProgress((prev) =>
        prev.map((progress) =>
          progress.file === file && progress.status === UploadStatus.UPLOADING
            ? {
                ...progress,
                progress: Math.min(progress.progress + 10, 90),
                status: progress.progress >= 80 ? UploadStatus.PROCESSING : UploadStatus.UPLOADING,
              }
            : progress
        )
      );
    }, 300);

    // Start the actual upload
    uploadMutation.mutate(file, {
      onSettled: () => {
        clearInterval(progressInterval);
      },
    });
  }, [uploadMutation]);

  const handleFileRemove = useCallback((file: File) => {
    setUploadProgress((prev) => prev.filter((progress) => progress.file !== file));
    if (parsedResumeData) {
      setParsedResumeData(null);
    }
  }, [parsedResumeData]);

  const handleNext = () => {
    if (parsedResumeData) {
      // Store parsed resume data in session storage for use in other components
      sessionStorage.setItem('resumeData', JSON.stringify(parsedResumeData));
      navigate('/job-description');
    }
  };

  const handlePreview = () => {
    setPreviewOpen(true);
  };

  const renderResumePreview = () => {
    if (!parsedResumeData) return null;

    return (
      <Box>
        <Typography variant="h6" gutterBottom>
          Personal Information
        </Typography>
        <List dense>
          <ListItem>
            <ListItemText primary="Name" secondary={parsedResumeData.personal_info.name} />
          </ListItem>
          <ListItem>
            <ListItemText primary="Email" secondary={parsedResumeData.personal_info.email} />
          </ListItem>
          <ListItem>
            <ListItemText primary="Phone" secondary={parsedResumeData.personal_info.phone} />
          </ListItem>
          {parsedResumeData.personal_info.location && (
            <ListItem>
              <ListItemText primary="Location" secondary={parsedResumeData.personal_info.location} />
            </ListItem>
          )}
        </List>

        <Divider sx={{ my: 2 }} />

        <Typography variant="h6" gutterBottom>
          Experience ({parsedResumeData.experience.length} positions)
        </Typography>
        <List dense>
          {parsedResumeData.experience.slice(0, 3).map((exp, index) => (
            <ListItem key={index}>
              <ListItemText
                primary={`${exp.position} at ${exp.company}`}
                secondary={`${exp.start_date} - ${exp.current ? 'Present' : exp.end_date}`}
              />
            </ListItem>
          ))}
          {parsedResumeData.experience.length > 3 && (
            <ListItem>
              <ListItemText secondary={`... and ${parsedResumeData.experience.length - 3} more positions`} />
            </ListItem>
          )}
        </List>

        <Divider sx={{ my: 2 }} />

        <Typography variant="h6" gutterBottom>
          Skills ({parsedResumeData.skills.length} skills)
        </Typography>
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, mb: 2 }}>
          {parsedResumeData.skills.slice(0, 10).map((skill, index) => (
            <Chip
              key={index}
              label={skill.name}
              size="small"
              color="primary"
              variant="outlined"
            />
          ))}
          {parsedResumeData.skills.length > 10 && (
            <Chip
              label={`+${parsedResumeData.skills.length - 10} more`}
              size="small"
              variant="outlined"
            />
          )}
        </Box>

        <Divider sx={{ my: 2 }} />

        <Typography variant="h6" gutterBottom>
          Education ({parsedResumeData.education.length} entries)
        </Typography>
        <List dense>
          {parsedResumeData.education.map((edu, index) => (
            <ListItem key={index}>
              <ListItemText
                primary={`${edu.degree} ${edu.field_of_study ? `in ${edu.field_of_study}` : ''}`}
                secondary={edu.institution}
              />
            </ListItem>
          ))}
        </List>
      </Box>
    );
  };

  const isUploadComplete = uploadProgress.some((progress) => progress.status === UploadStatus.SUCCESS);

  return (
    <Box>
      <Typography variant="h3" gutterBottom>
        Upload Your Resume
      </Typography>
      <Typography variant="body1" color="text.secondary" paragraph>
        Upload your current resume to begin the AI-powered tailoring process. We support PDF files and will extract all the relevant information automatically.
      </Typography>

      <Card sx={{ mb: 3 }}>
        <CardContent>
          <FileUpload
            onFileSelect={handleFileSelect}
            onFileRemove={handleFileRemove}
            uploadProgress={uploadProgress}
            acceptedFileTypes={['.pdf']}
            maxFileSize={10 * 1024 * 1024} // 10MB
            disabled={uploadMutation.isPending}
          />
        </CardContent>
      </Card>

      {isUploadComplete && parsedResumeData && (
        <Card sx={{ mb: 3 }}>
          <CardContent>
            <Typography variant="h5" gutterBottom>
              Resume Successfully Parsed!
            </Typography>
            <Alert severity="success" sx={{ mb: 2 }}>
              We've successfully extracted information from your resume. Review the details below and proceed to the next step.
            </Alert>
            
            <Box sx={{ mb: 2 }}>
              <Button
                variant="outlined"
                startIcon={<PreviewIcon />}
                onClick={handlePreview}
                sx={{ mr: 2 }}
              >
                Preview Extracted Data
              </Button>
            </Box>

            <Typography variant="body2" color="text.secondary">
              Extracted: {parsedResumeData.experience.length} work experiences, {parsedResumeData.skills.length} skills, {parsedResumeData.education.length} education entries
            </Typography>
          </CardContent>
        </Card>
      )}

      <Box sx={{ display: 'flex', justifyContent: 'flex-end', gap: 2 }}>
        <Button
          variant="contained"
          size="large"
          endIcon={<NextIcon />}
          onClick={handleNext}
          disabled={!isUploadComplete || !parsedResumeData}
        >
          Continue to Job Description
        </Button>
      </Box>

      <Dialog
        open={previewOpen}
        onClose={() => setPreviewOpen(false)}
        maxWidth="md"
        fullWidth
      >
        <DialogTitle>Extracted Resume Data Preview</DialogTitle>
        <DialogContent dividers>
          {renderResumePreview()}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setPreviewOpen(false)}>Close</Button>
          <Button variant="contained" onClick={handleNext} endIcon={<NextIcon />}>
            Looks Good - Continue
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default ResumeUpload;