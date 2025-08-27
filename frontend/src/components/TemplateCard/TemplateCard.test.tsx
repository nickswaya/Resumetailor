import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { ThemeProvider, createTheme } from '@mui/material/styles';
import TemplateCard from './TemplateCard';
import { Template, TemplateCategory } from '../../types';

const theme = createTheme();

const renderWithTheme = (component: React.ReactElement) => {
  return render(
    <ThemeProvider theme={theme}>
      {component}
    </ThemeProvider>
  );
};

describe('TemplateCard Component', () => {
  const mockOnSelect = jest.fn();
  const mockOnPreview = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
  });

  const baseTemplate: Template = {
    id: 'template-1',
    name: 'Modern Professional',
    description: 'A clean and modern template suitable for professionals',
    category: TemplateCategory.MODERN,
    features: ['ATS-friendly', 'Clean layout', 'Professional styling', 'Easy to read', 'Customizable colors']
  };

  const templateWithThumbnail: Template = {
    ...baseTemplate,
    thumbnail_url: 'https://example.com/thumbnail.jpg',
    preview_url: 'https://example.com/preview.jpg'
  };

  const templateWithIndustries = {
    ...baseTemplate,
    industries: ['Technology', 'Finance', 'Healthcare', 'Education', 'Marketing']
  } as Template;

  it('renders without crashing', () => {
    renderWithTheme(
      <TemplateCard 
        template={baseTemplate}
        onSelect={mockOnSelect}
        onPreview={mockOnPreview}
      />
    );
    
    expect(screen.getByText('Modern Professional')).toBeInTheDocument();
  });

  it('displays template name and description', () => {
    renderWithTheme(
      <TemplateCard 
        template={baseTemplate}
        onSelect={mockOnSelect}
        onPreview={mockOnPreview}
      />
    );
    
    expect(screen.getByText('Modern Professional')).toBeInTheDocument();
    expect(screen.getByText('A clean and modern template suitable for professionals')).toBeInTheDocument();
  });

  it('displays template category with correct formatting', () => {
    renderWithTheme(
      <TemplateCard 
        template={baseTemplate}
        onSelect={mockOnSelect}
        onPreview={mockOnPreview}
      />
    );
    
    expect(screen.getByText('Modern')).toBeInTheDocument();
  });

  it('displays template features', () => {
    renderWithTheme(
      <TemplateCard 
        template={baseTemplate}
        onSelect={mockOnSelect}
        onPreview={mockOnPreview}
      />
    );
    
    expect(screen.getByText('Features:')).toBeInTheDocument();
    expect(screen.getByText('ATS-friendly')).toBeInTheDocument();
    expect(screen.getByText('Clean layout')).toBeInTheDocument();
    expect(screen.getByText('Professional styling')).toBeInTheDocument();
    expect(screen.getByText('Easy to read')).toBeInTheDocument();
  });

  it('shows feature count when more than 4 features', () => {
    renderWithTheme(
      <TemplateCard 
        template={baseTemplate}
        onSelect={mockOnSelect}
        onPreview={mockOnPreview}
      />
    );
    
    // Should show "+1" chip for the 5th feature
    expect(screen.getByText('+1')).toBeInTheDocument();
  });

  it('displays industries when provided', () => {
    renderWithTheme(
      <TemplateCard 
        template={templateWithIndustries}
        onSelect={mockOnSelect}
        onPreview={mockOnPreview}
      />
    );
    
    expect(screen.getByText('Best for:')).toBeInTheDocument();
    expect(screen.getByText('Technology')).toBeInTheDocument();
    expect(screen.getByText('Finance')).toBeInTheDocument();
    expect(screen.getByText('Healthcare')).toBeInTheDocument();
    // Should show "+2" for remaining industries
    expect(screen.getByText('+2')).toBeInTheDocument();
  });

  it('displays placeholder when no thumbnail is provided', () => {
    renderWithTheme(
      <TemplateCard 
        template={baseTemplate}
        onSelect={mockOnSelect}
        onPreview={mockOnPreview}
      />
    );
    
    expect(screen.getByText('Template Preview')).toBeInTheDocument();
  });

  it('handles thumbnail image when provided', () => {
    renderWithTheme(
      <TemplateCard 
        template={templateWithThumbnail}
        onSelect={mockOnSelect}
        onPreview={mockOnPreview}
      />
    );
    
    // When thumbnail is provided, the placeholder text should not be shown
    expect(screen.queryByText('Template Preview')).not.toBeInTheDocument();
  });

  describe('Template Selection', () => {
    it('shows "Select Template" button when not selected', () => {
      renderWithTheme(
        <TemplateCard 
          template={baseTemplate}
          selected={false}
          onSelect={mockOnSelect}
          onPreview={mockOnPreview}
        />
      );
      
      expect(screen.getByText('Select Template')).toBeInTheDocument();
    });

    it('shows "Selected" button when template is selected', () => {
      renderWithTheme(
        <TemplateCard 
          template={baseTemplate}
          selected={true}
          onSelect={mockOnSelect}
          onPreview={mockOnPreview}
        />
      );
      
      expect(screen.getByText('Selected')).toBeInTheDocument();
    });

    it('calls onSelect when select button is clicked', () => {
      renderWithTheme(
        <TemplateCard 
          template={baseTemplate}
          onSelect={mockOnSelect}
          onPreview={mockOnPreview}
        />
      );
      
      const selectButton = screen.getByText('Select Template');
      fireEvent.click(selectButton);
      
      expect(mockOnSelect).toHaveBeenCalledWith(baseTemplate);
    });
  });

  describe('Category Display', () => {
    it('displays correct text for EXECUTIVE category', () => {
      const executiveTemplate: Template = {
        ...baseTemplate,
        category: TemplateCategory.EXECUTIVE
      };
      
      renderWithTheme(
        <TemplateCard 
          template={executiveTemplate}
          onSelect={mockOnSelect}
          onPreview={mockOnPreview}
        />
      );
      
      expect(screen.getByText('Executive')).toBeInTheDocument();
    });

    it('displays correct text for CREATIVE category', () => {
      const creativeTemplate: Template = {
        ...baseTemplate,
        category: TemplateCategory.CREATIVE
      };
      
      renderWithTheme(
        <TemplateCard 
          template={creativeTemplate}
          onSelect={mockOnSelect}
          onPreview={mockOnPreview}
        />
      );
      
      expect(screen.getByText('Creative')).toBeInTheDocument();
    });

    it('displays correct text for CLASSIC category', () => {
      const classicTemplate: Template = {
        ...baseTemplate,
        category: TemplateCategory.CLASSIC
      };
      
      renderWithTheme(
        <TemplateCard 
          template={classicTemplate}
          onSelect={mockOnSelect}
          onPreview={mockOnPreview}
        />
      );
      
      expect(screen.getByText('Classic')).toBeInTheDocument();
    });
  });

  describe('Visual States', () => {
    it('applies selected styling when template is selected', () => {
      renderWithTheme(
        <TemplateCard 
          template={baseTemplate}
          selected={true}
          onSelect={mockOnSelect}
          onPreview={mockOnPreview}
        />
      );
      
      const button = screen.getByText('Selected');
      expect(button.closest('.MuiButton-contained')).toBeInTheDocument();
    });

    it('applies default styling when template is not selected', () => {
      renderWithTheme(
        <TemplateCard 
          template={baseTemplate}
          selected={false}
          onSelect={mockOnSelect}
          onPreview={mockOnPreview}
        />
      );
      
      const button = screen.getByText('Select Template');
      expect(button.closest('.MuiButton-outlined')).toBeInTheDocument();
    });
  });

  describe('Edge Cases', () => {
    it('handles template without features gracefully', () => {
      const templateWithoutFeatures: Template = {
        ...baseTemplate,
        features: []
      };
      
      renderWithTheme(
        <TemplateCard 
          template={templateWithoutFeatures}
          onSelect={mockOnSelect}
          onPreview={mockOnPreview}
        />
      );
      
      expect(screen.getByText('Features:')).toBeInTheDocument();
      // Should not crash when no features are present
    });

    it('handles missing optional properties', () => {
      const minimalTemplate: Template = {
        id: 'minimal',
        name: 'Minimal Template',
        description: 'Basic template',
        category: TemplateCategory.MINIMAL,
        features: ['Basic styling']
      };
      
      renderWithTheme(
        <TemplateCard 
          template={minimalTemplate}
          onSelect={mockOnSelect}
          onPreview={mockOnPreview}
        />
      );
      
      expect(screen.getByText('Minimal Template')).toBeInTheDocument();
      expect(screen.queryByText('Best for:')).not.toBeInTheDocument();
    });
  });
});