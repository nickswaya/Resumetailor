import React, { useCallback, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import {
  Box,
  Typography,
  Paper,
  LinearProgress,
  Alert,
  Chip,
  IconButton,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  ListItemSecondaryAction,
} from '@mui/material';
import {
  CloudUpload as UploadIcon,
  Description as FileIcon,
  Delete as DeleteIcon,
  CheckCircle as SuccessIcon,
  Error as ErrorIcon,
} from '@mui/icons-material';
import { UploadProgress, UploadStatus } from '../../types';

interface FileUploadProps {
  onFileSelect: (file: File) => void;
  onFileRemove: (file: File) => void;
  uploadProgress?: UploadProgress[];
  acceptedFileTypes?: string[];
  maxFileSize?: number;
  multiple?: boolean;
  disabled?: boolean;
}

const FileUpload: React.FC<FileUploadProps> = ({
  onFileSelect,
  onFileRemove,
  uploadProgress = [],
  acceptedFileTypes = ['.pdf'],
  maxFileSize = 10 * 1024 * 1024, // 10MB
  multiple = false,
  disabled = false,
}) => {
  const [dragActive, setDragActive] = useState(false);

  const onDrop = useCallback(
    (acceptedFiles: File[], rejectedFiles: any[]) => {
      if (rejectedFiles.length > 0) {
        // Handle rejected files
        console.warn('Some files were rejected:', rejectedFiles);
      }

      acceptedFiles.forEach((file) => {
        onFileSelect(file);
      });
    },
    [onFileSelect]
  );

  const {
    getRootProps,
    getInputProps,
    isDragActive,
    isDragAccept,
    isDragReject,
  } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': acceptedFileTypes.includes('.pdf') ? ['.pdf'] : [],
      'application/msword': acceptedFileTypes.includes('.doc') ? ['.doc'] : [],
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
        acceptedFileTypes.includes('.docx') ? ['.docx'] : [],
    },
    maxSize: maxFileSize,
    multiple,
    disabled,
  });

  const getStatusIcon = (status: UploadStatus) => {
    switch (status) {
      case UploadStatus.SUCCESS:
        return <SuccessIcon color="success" />;
      case UploadStatus.ERROR:
        return <ErrorIcon color="error" />;
      default:
        return <FileIcon />;
    }
  };

  const getStatusColor = (status: UploadStatus) => {
    switch (status) {
      case UploadStatus.SUCCESS:
        return 'success';
      case UploadStatus.ERROR:
        return 'error';
      case UploadStatus.UPLOADING:
      case UploadStatus.PROCESSING:
        return 'primary';
      default:
        return 'default';
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const dropzoneStyle = {
    border: `2px dashed ${
      isDragAccept ? '#4caf50' : isDragReject ? '#f44336' : '#ccc'
    }`,
    borderRadius: 2,
    padding: 4,
    textAlign: 'center' as const,
    cursor: disabled ? 'not-allowed' : 'pointer',
    backgroundColor: isDragActive ? 'rgba(33, 150, 243, 0.04)' : 'transparent',
    transition: 'all 0.2s ease-in-out',
    opacity: disabled ? 0.6 : 1,
  };

  return (
    <Box>
      <Paper sx={dropzoneStyle} {...getRootProps()}>
        <input {...getInputProps()} />
        <Box sx={{ py: 4 }}>
          <UploadIcon sx={{ fontSize: 64, color: 'text.secondary', mb: 2 }} />
          <Typography variant="h6" gutterBottom>
            {isDragActive
              ? 'Drop your files here'
              : 'Drag & drop your resume here, or click to browse'}
          </Typography>
          <Typography variant="body2" color="text.secondary" paragraph>
            Supported formats: {acceptedFileTypes.join(', ')}
          </Typography>
          <Typography variant="caption" color="text.secondary">
            Maximum file size: {formatFileSize(maxFileSize)}
          </Typography>
        </Box>
      </Paper>

      {uploadProgress.length > 0 && (
        <Box sx={{ mt: 3 }}>
          <Typography variant="h6" gutterBottom>
            Upload Progress
          </Typography>
          <List>
            {uploadProgress.map((progress, index) => (
              <ListItem key={index} sx={{ px: 0 }}>
                <ListItemIcon>{getStatusIcon(progress.status)}</ListItemIcon>
                <ListItemText
                  primary={
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      <Typography variant="body2" noWrap>
                        {progress.file.name}
                      </Typography>
                      <Chip
                        size="small"
                        label={progress.status}
                        color={getStatusColor(progress.status) as any}
                        variant="outlined"
                      />
                    </Box>
                  }
                  secondary={
                    <Box sx={{ mt: 1 }}>
                      <Typography variant="caption" color="text.secondary">
                        {formatFileSize(progress.file.size)}
                      </Typography>
                      {(progress.status === UploadStatus.UPLOADING ||
                        progress.status === UploadStatus.PROCESSING) && (
                        <LinearProgress
                          variant="determinate"
                          value={progress.progress}
                          sx={{ mt: 1 }}
                        />
                      )}
                      {progress.error && (
                        <Alert severity="error" sx={{ mt: 1 }}>
                          {progress.error}
                        </Alert>
                      )}
                    </Box>
                  }
                />
                <ListItemSecondaryAction>
                  <IconButton
                    edge="end"
                    onClick={() => onFileRemove(progress.file)}
                    disabled={progress.status === UploadStatus.UPLOADING}
                  >
                    <DeleteIcon />
                  </IconButton>
                </ListItemSecondaryAction>
              </ListItem>
            ))}
          </List>
        </Box>
      )}

      <Box sx={{ mt: 2 }}>
        <Alert severity="info">
          <Typography variant="body2">
            <strong>Tips for best results:</strong>
            <br />
            • Upload your most recent resume in PDF format
            <br />
            • Ensure all text is searchable (not scanned images)
            <br />
            • Include complete contact information
            <br />• Use standard resume sections (Experience, Education, Skills)
          </Typography>
        </Alert>
      </Box>
    </Box>
  );
};

export default FileUpload;