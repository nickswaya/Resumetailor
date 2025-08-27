import React from 'react';
import { render, screen } from '@testing-library/react';
import { ThemeProvider, createTheme } from '@mui/material/styles';
import FileUpload from './FileUpload';

// Mock react-dropzone for testing
jest.mock('react-dropzone', () => ({
  useDropzone: () => ({
    getRootProps: () => ({}),
    getInputProps: () => ({}),
    isDragActive: false,
    isDragAccept: false,
    isDragReject: false,
  }),
}));

const theme = createTheme();

const renderWithTheme = (component: React.ReactElement) => {
  return render(
    <ThemeProvider theme={theme}>
      {component}
    </ThemeProvider>
  );
};

describe('FileUpload Component', () => {
  const mockOnFileSelect = jest.fn();
  const mockOnFileRemove = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders without crashing', () => {
    renderWithTheme(
      <FileUpload 
        onFileSelect={mockOnFileSelect} 
        onFileRemove={mockOnFileRemove} 
      />
    );
    
    expect(screen.getByText(/drag & drop your resume here/i)).toBeInTheDocument();
  });

  it('displays correct file type information', () => {
    renderWithTheme(
      <FileUpload 
        onFileSelect={mockOnFileSelect} 
        onFileRemove={mockOnFileRemove}
        acceptedFileTypes={['.pdf', '.docx']}
      />
    );
    
    expect(screen.getByText('Supported formats: .pdf, .docx')).toBeInTheDocument();
  });

  it('displays correct file size limit', () => {
    const maxSize = 5 * 1024 * 1024; // 5MB
    renderWithTheme(
      <FileUpload 
        onFileSelect={mockOnFileSelect} 
        onFileRemove={mockOnFileRemove}
        maxFileSize={maxSize}
      />
    );
    
    expect(screen.getByText('Maximum file size: 5 MB')).toBeInTheDocument();
  });

  it('shows upload tips in alert box', () => {
    renderWithTheme(
      <FileUpload 
        onFileSelect={mockOnFileSelect} 
        onFileRemove={mockOnFileRemove} 
      />
    );
    
    expect(screen.getByText(/Tips for best results/)).toBeInTheDocument();
    expect(screen.getByText(/Upload your most recent resume in PDF format/)).toBeInTheDocument();
  });

  it('uses default values when props are not provided', () => {
    renderWithTheme(
      <FileUpload 
        onFileSelect={mockOnFileSelect} 
        onFileRemove={mockOnFileRemove} 
      />
    );
    
    expect(screen.getByText('Supported formats: .pdf')).toBeInTheDocument();
    expect(screen.getByText('Maximum file size: 10 MB')).toBeInTheDocument();
  });

  it('handles empty upload progress array gracefully', () => {
    renderWithTheme(
      <FileUpload 
        onFileSelect={mockOnFileSelect} 
        onFileRemove={mockOnFileRemove}
        uploadProgress={[]}
      />
    );
    
    expect(screen.queryByText('Upload Progress')).not.toBeInTheDocument();
  });
});