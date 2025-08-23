import React from 'react';
import {
  Card,
  CardContent,
  CardMedia,
  CardActions,
  Typography,
  Button,
  Chip,
  Box,
  Rating,
  IconButton,
} from '@mui/material';
import {
  Visibility as PreviewIcon,
  Star as StarIcon,
  Business as BusinessIcon,
  Brush as CreativeIcon,
  Computer as TechIcon,
  School as AcademicIcon,
} from '@mui/icons-material';
import { Template, TemplateCategory } from '../../types';

interface TemplateCardProps {
  template: Template;
  selected?: boolean;
  onSelect: (template: Template) => void;
  onPreview: (template: Template) => void;
}

const TemplateCard: React.FC<TemplateCardProps> = ({
  template,
  selected = false,
  onSelect,
  onPreview,
}) => {
  const getCategoryIcon = (category: TemplateCategory) => {
    switch (category) {
      case TemplateCategory.EXECUTIVE:
        return <BusinessIcon />;
      case TemplateCategory.CREATIVE:
        return <CreativeIcon />;
      case TemplateCategory.MODERN:
        return <TechIcon />;
      default:
        return <AcademicIcon />;
    }
  };

  const getCategoryColor = (category: TemplateCategory) => {
    switch (category) {
      case TemplateCategory.EXECUTIVE:
        return 'primary';
      case TemplateCategory.CREATIVE:
        return 'secondary';
      case TemplateCategory.MODERN:
        return 'info';
      case TemplateCategory.CLASSIC:
        return 'success';
      default:
        return 'default';
    }
  };

  const formatCategoryName = (category: TemplateCategory) => {
    return category.charAt(0).toUpperCase() + category.slice(1).toLowerCase();
  };

  return (
    <Card
      sx={{
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        cursor: 'pointer',
        border: selected ? 2 : 1,
        borderColor: selected ? 'primary.main' : 'divider',
        boxShadow: selected ? 4 : 1,
        transition: 'all 0.2s ease-in-out',
        '&:hover': {
          boxShadow: 4,
          borderColor: 'primary.light',
        },
      }}
      onClick={() => onSelect(template)}
    >
      {/* Template Preview Image */}
      <CardMedia
        component="div"
        sx={{
          height: 300,
          backgroundColor: 'grey.100',
          backgroundImage: template.thumbnail_url 
            ? `url(${template.thumbnail_url})` 
            : 'linear-gradient(45deg, #f0f0f0 25%, transparent 25%), linear-gradient(-45deg, #f0f0f0 25%, transparent 25%), linear-gradient(45deg, transparent 75%, #f0f0f0 75%), linear-gradient(-45deg, transparent 75%, #f0f0f0 75%)',
          backgroundSize: template.thumbnail_url ? 'cover' : '20px 20px',
          backgroundPosition: template.thumbnail_url ? 'center' : '0 0, 0 10px, 10px -10px, -10px 0px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          position: 'relative',
        }}
      >
        {!template.thumbnail_url && (
          <Typography variant="h6" color="text.secondary">
            Template Preview
          </Typography>
        )}
        
        {/* Preview Button Overlay */}
        <Box
          sx={{
            position: 'absolute',
            top: 8,
            right: 8,
            opacity: 0,
            transition: 'opacity 0.2s ease-in-out',
            '.MuiCard-root:hover &': {
              opacity: 1,
            },
          }}
        >
          <IconButton
            size="small"
            sx={{
              backgroundColor: 'rgba(255, 255, 255, 0.9)',
              '&:hover': {
                backgroundColor: 'white',
              },
            }}
            onClick={(e) => {
              e.stopPropagation();
              onPreview(template);
            }}
          >
            <PreviewIcon />
          </IconButton>
        </Box>

        {/* Selection Indicator */}
        {selected && (
          <Box
            sx={{
              position: 'absolute',
              top: 8,
              left: 8,
              backgroundColor: 'primary.main',
              borderRadius: '50%',
              p: 1,
            }}
          >
            <StarIcon sx={{ color: 'white', fontSize: 20 }} />
          </Box>
        )}
      </CardMedia>

      <CardContent sx={{ flexGrow: 1 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', mb: 1 }}>
          <Typography variant="h6" component="h3" sx={{ flexGrow: 1 }}>
            {template.name}
          </Typography>
          <Chip
            size="small"
            label={formatCategoryName(template.category)}
            color={getCategoryColor(template.category) as any}
            icon={getCategoryIcon(template.category)}
          />
        </Box>

        <Typography variant="body2" color="text.secondary" paragraph>
          {template.description}
        </Typography>

        {/* Industries */}
        {(template as any).industries && (template as any).industries.length > 0 && (
          <Box sx={{ mb: 2 }}>
            <Typography variant="caption" color="text.secondary" gutterBottom>
              Best for:
            </Typography>
            <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
              {(template as any).industries.slice(0, 3).map((industry: string, index: number) => (
                <Chip
                  key={index}
                  label={industry}
                  size="small"
                  variant="outlined"
                  sx={{ fontSize: '0.7rem', height: 20 }}
                />
              ))}
              {(template as any).industries.length > 3 && (
                <Chip
                  label={`+${(template as any).industries.length - 3}`}
                  size="small"
                  variant="outlined"
                  sx={{ fontSize: '0.7rem', height: 20 }}
                />
              )}
            </Box>
          </Box>
        )}

        {/* Features */}
        <Box>
          <Typography variant="caption" color="text.secondary" gutterBottom>
            Features:
          </Typography>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
            {template.features.slice(0, 4).map((feature, index) => (
              <Chip
                key={index}
                label={feature}
                size="small"
                color="default"
                sx={{ fontSize: '0.7rem', height: 20 }}
              />
            ))}
            {template.features.length > 4 && (
              <Chip
                label={`+${template.features.length - 4}`}
                size="small"
                color="default"
                sx={{ fontSize: '0.7rem', height: 20 }}
              />
            )}
          </Box>
        </Box>
      </CardContent>

      <CardActions sx={{ p: 2, pt: 0 }}>
        <Button
          fullWidth
          variant={selected ? 'contained' : 'outlined'}
          onClick={(e) => {
            e.stopPropagation();
            onSelect(template);
          }}
        >
          {selected ? 'Selected' : 'Select Template'}
        </Button>
      </CardActions>
    </Card>
  );
};

export default TemplateCard;