import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Box,
  Typography,
  Grid,
  Card,
  CardContent,
  Button,
  Tabs,
  Tab,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Chip,
  Alert,
  CircularProgress,
  TextField,
  InputAdornment,
  Divider,
} from '@mui/material';
import {
  ArrowForward as NextIcon,
  ArrowBack as BackIcon,
  Search as SearchIcon,
  Visibility as PreviewIcon,
  Recommend as RecommendIcon,
} from '@mui/icons-material';

import TemplateCard from '../../components/TemplateCard/TemplateCard';
import { Template, TemplateCategory } from '../../types';
import apiService from '../../services/api';

const TemplateSelection: React.FC = () => {
  const [selectedTemplate, setSelectedTemplate] = useState<Template | null>(null);
  const [categoryFilter, setCategoryFilter] = useState<TemplateCategory | 'all'>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewTemplate, setPreviewTemplate] = useState<Template | null>(null);
  const [recommendations, setRecommendations] = useState<string[]>([]);
  const navigate = useNavigate();

  // Load saved template selection
  useEffect(() => {
    const savedTemplateId = sessionStorage.getItem('selectedTemplateId');
    if (savedTemplateId) {
      // We'll set this once templates are loaded
    }
  }, []);

  const { data: templates = [], isLoading, error } = useQuery<Template[]>({
    queryKey: ['templates'],
    queryFn: () => apiService.getTemplates(),
    staleTime: 0,
    gcTime: 0,
    retry: 1,
  });

  // Debug logging
  console.log('TemplateSelection: isLoading =', isLoading);
  console.log('TemplateSelection: error =', error);
  console.log('TemplateSelection: templates =', templates);
  console.log('TemplateSelection: templates.length =', templates?.length);

  // Set saved template once templates are loaded
  useEffect(() => {
    const savedTemplateId = sessionStorage.getItem('selectedTemplateId');
    if (savedTemplateId && templates.length > 0) {
      const savedTemplate = templates.find((t: Template) => t.id === savedTemplateId);
      if (savedTemplate) {
        setSelectedTemplate(savedTemplate);
      }
    }
  }, [templates]);

  // Generate recommendations based on job description
  useEffect(() => {
    const jobDescription = sessionStorage.getItem('jobDescription');
    if (jobDescription) {
      const parsed = JSON.parse(jobDescription);
      generateRecommendations(parsed);
    }
  }, []);

  const generateRecommendations = (jobData: any) => {
    const recs: string[] = [];
    const title = jobData.title?.toLowerCase() || '';
    const description = jobData.description?.toLowerCase() || '';

    // Industry-based recommendations
    if (title.includes('software') || title.includes('engineer') || title.includes('developer') || 
        description.includes('programming') || description.includes('coding')) {
      recs.push('modern', 'minimal');
    }
    if (title.includes('manager') || title.includes('director') || title.includes('executive') || 
        description.includes('leadership') || description.includes('management')) {
      recs.push('executive', 'classic');
    }
    if (title.includes('design') || title.includes('creative') || title.includes('marketing') || 
        description.includes('creative') || description.includes('design')) {
      recs.push('creative', 'modern');
    }
    if (title.includes('finance') || title.includes('accounting') || title.includes('analyst') ||
        description.includes('financial') || description.includes('analysis')) {
      recs.push('classic', 'executive');
    }

    setRecommendations(recs);
  };

  const filteredTemplates = templates.filter((template: Template) => {
    const matchesCategory = categoryFilter === 'all' || template.category === categoryFilter;
    const matchesSearch = searchQuery === '' || 
      template.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      template.description.toLowerCase().includes(searchQuery.toLowerCase()) ||
      template.industry?.some(industry => 
        industry.toLowerCase().includes(searchQuery.toLowerCase())
      );
    return matchesCategory && matchesSearch;
  });

  const recommendedTemplates = templates.filter((template: Template) =>
    recommendations.includes(template.category)
  );

  const handleTemplateSelect = (template: Template) => {
    setSelectedTemplate(template);
    sessionStorage.setItem('selectedTemplateId', template.id);
  };

  const handlePreview = async (template: Template) => {
    setPreviewTemplate(template);
    setPreviewOpen(true);
  };

  const handleNext = () => {
    if (selectedTemplate) {
      navigate('/questionnaire');
    }
  };

  const handleBack = () => {
    navigate('/job-description');
  };

  const categories = [
    { value: 'all', label: 'All Templates' },
    { value: TemplateCategory.MODERN, label: 'Modern' },
    { value: TemplateCategory.CLASSIC, label: 'Classic' },
    { value: TemplateCategory.CREATIVE, label: 'Creative' },
    { value: TemplateCategory.MINIMAL, label: 'Minimal' },
    { value: TemplateCategory.EXECUTIVE, label: 'Executive' },
  ];

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: 400 }}>
        <CircularProgress />
      </Box>
    );
  }

  if (error) {
    return (
      <Alert severity="error">
        Failed to load templates. Please try again later.
      </Alert>
    );
  }

  return (
    <Box>
      <Typography variant="h3" gutterBottom>
        Select Template
      </Typography>
      <Typography variant="body1" color="text.secondary" paragraph>
        Choose a professional template that matches your industry and career level. Our AI will customize the selected template with your information.
      </Typography>

      {/* Recommendations */}
      {recommendedTemplates.length > 0 && (
        <Card sx={{ mb: 3 }}>
          <CardContent>
            <Typography variant="h6" gutterBottom sx={{ display: 'flex', alignItems: 'center' }}>
              <RecommendIcon sx={{ mr: 1 }} />
              Recommended for Your Job
            </Typography>
            <Typography variant="body2" color="text.secondary" paragraph>
              Based on your job description, these templates are recommended for your industry and role.
            </Typography>
            <Grid container spacing={2}>
              {recommendedTemplates.slice(0, 3).map((template: Template) => (
                <Grid size={{ xs: 12, sm: 6, md: 4 }} key={template.id}>
                  <TemplateCard
                    template={template}
                    selected={selectedTemplate?.id === template.id}
                    onSelect={handleTemplateSelect}
                    onPreview={handlePreview}
                  />
                </Grid>
              ))}
            </Grid>
          </CardContent>
        </Card>
      )}

      {/* Filters */}
      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Box sx={{ display: 'flex', gap: 2, alignItems: 'center', flexWrap: 'wrap' }}>
            <FormControl size="small" sx={{ minWidth: 200 }}>
              <InputLabel>Category</InputLabel>
              <Select
                value={categoryFilter}
                label="Category"
                onChange={(e) => setCategoryFilter(e.target.value as TemplateCategory | 'all')}
              >
                {categories.map((category) => (
                  <MenuItem key={category.value} value={category.value}>
                    {category.label}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
            <TextField
              size="small"
              placeholder="Search templates..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              InputProps={{
                startAdornment: (
                  <InputAdornment position="start">
                    <SearchIcon />
                  </InputAdornment>
                ),
              }}
              sx={{ minWidth: 250 }}
            />
            {(categoryFilter !== 'all' || searchQuery) && (
              <Button
                variant="outlined"
                onClick={() => {
                  setCategoryFilter('all');
                  setSearchQuery('');
                }}
              >
                Clear Filters
              </Button>
            )}
          </Box>
        </CardContent>
      </Card>

      {/* Selected Template Display */}
      {selectedTemplate && (
        <Alert severity="success" sx={{ mb: 3 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <Box>
              <Typography variant="subtitle1" fontWeight="bold">
                Selected: {selectedTemplate.name}
              </Typography>
              <Typography variant="body2">
                {selectedTemplate.description}
              </Typography>
            </Box>
            <Button
              size="small"
              startIcon={<PreviewIcon />}
              onClick={() => handlePreview(selectedTemplate)}
            >
              Preview
            </Button>
          </Box>
        </Alert>
      )}

      {/* Template Grid */}
      <Grid container spacing={3}>
        {filteredTemplates.map((template: Template) => (
          <Grid size={{ xs: 12, sm: 6, md: 4 }} key={template.id}>
            <TemplateCard
              template={template}
              selected={selectedTemplate?.id === template.id}
              onSelect={handleTemplateSelect}
              onPreview={handlePreview}
            />
          </Grid>
        ))}
      </Grid>

      {filteredTemplates.length === 0 && (
        <Box sx={{ textAlign: 'center', py: 6 }}>
          <Typography variant="h6" color="text.secondary">
            No templates found matching your criteria.
          </Typography>
          <Button
            variant="outlined"
            onClick={() => {
              setCategoryFilter('all');
              setSearchQuery('');
            }}
            sx={{ mt: 2 }}
          >
            Show All Templates
          </Button>
        </Box>
      )}

      <Divider sx={{ my: 4 }} />

      {/* Navigation Buttons */}
      <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
        <Button
          variant="outlined"
          size="large"
          startIcon={<BackIcon />}
          onClick={handleBack}
        >
          Back to Job Description
        </Button>
        <Button
          variant="contained"
          size="large"
          endIcon={<NextIcon />}
          onClick={handleNext}
          disabled={!selectedTemplate}
        >
          Continue to Questionnaire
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
          Template Preview: {previewTemplate?.name}
        </DialogTitle>
        <DialogContent>
          {previewTemplate && (
            <Box>
              <Typography variant="body1" paragraph>
                {previewTemplate.description}
              </Typography>
              
              <Box sx={{ mb: 2 }}>
                <Typography variant="subtitle2" gutterBottom>
                  Category:
                </Typography>
                <Chip
                  label={previewTemplate.category.charAt(0).toUpperCase() + previewTemplate.category.slice(1)}
                  color="primary"
                  variant="outlined"
                />
              </Box>

              {previewTemplate.industry && previewTemplate.industry.length > 0 && (
                <Box sx={{ mb: 2 }}>
                  <Typography variant="subtitle2" gutterBottom>
                    Best for Industries:
                  </Typography>
                  <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
                    {previewTemplate.industry.map((industry, index) => (
                      <Chip key={index} label={industry} size="small" variant="outlined" />
                    ))}
                  </Box>
                </Box>
              )}

              <Box>
                <Typography variant="subtitle2" gutterBottom>
                  Features:
                </Typography>
                <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
                  {previewTemplate.features.map((feature, index) => (
                    <Chip key={index} label={feature} size="small" color="secondary" variant="outlined" />
                  ))}
                </Box>
              </Box>

              {/* Mock preview area */}
              <Box
                sx={{
                  mt: 3,
                  height: 400,
                  backgroundColor: 'grey.100',
                  borderRadius: 1,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <Typography variant="h6" color="text.secondary">
                  Live Preview Coming Soon
                </Typography>
              </Box>
            </Box>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setPreviewOpen(false)}>Close</Button>
          {previewTemplate && (
            <Button
              variant="contained"
              onClick={() => {
                handleTemplateSelect(previewTemplate);
                setPreviewOpen(false);
              }}
            >
              Select This Template
            </Button>
          )}
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default TemplateSelection;