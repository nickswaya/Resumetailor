import React from 'react';
import {
  Box,
  Stepper,
  Step,
  StepLabel,
  LinearProgress,
  Typography,
  Card,
  CardContent,
} from '@mui/material';
import { CheckCircle as CompletedIcon } from '@mui/icons-material';

interface ProgressIndicatorProps {
  currentStep: number;
  totalSteps: number;
  stepLabels?: string[];
  completedSteps?: number[];
  variant?: 'stepper' | 'linear' | 'circular';
  showPercentage?: boolean;
}

const ProgressIndicator: React.FC<ProgressIndicatorProps> = ({
  currentStep,
  totalSteps,
  stepLabels = [],
  completedSteps = [],
  variant = 'linear',
  showPercentage = true,
}) => {
  const progressPercentage = ((currentStep - 1) / (totalSteps - 1)) * 100;
  const completionPercentage = (completedSteps.length / totalSteps) * 100;

  if (variant === 'stepper' && stepLabels.length > 0) {
    return (
      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Stepper activeStep={currentStep - 1} alternativeLabel>
            {stepLabels.map((label, index) => {
              const stepNumber = index + 1;
              const isCompleted = completedSteps.includes(stepNumber);
              const isCurrent = stepNumber === currentStep;
              
              return (
                <Step key={index} completed={isCompleted}>
                  <StepLabel
                    sx={{
                      '& .MuiStepLabel-label': {
                        color: isCurrent ? 'primary.main' : isCompleted ? 'success.main' : 'text.secondary',
                        fontWeight: isCurrent ? 'bold' : 'normal',
                      },
                    }}
                  >
                    {label}
                  </StepLabel>
                </Step>
              );
            })}
          </Stepper>
          
          {showPercentage && (
            <Box sx={{ mt: 2, textAlign: 'center' }}>
              <Typography variant="body2" color="text.secondary">
                Step {currentStep} of {totalSteps} ({Math.round(completionPercentage)}% complete)
              </Typography>
            </Box>
          )}
        </CardContent>
      </Card>
    );
  }

  return (
    <Card sx={{ mb: 3 }}>
      <CardContent>
        <Box sx={{ display: 'flex', alignItems: 'center', mb: 1 }}>
          <Typography variant="h6" sx={{ flexGrow: 1 }}>
            Progress
          </Typography>
          {showPercentage && (
            <Typography variant="body2" color="text.secondary">
              {Math.round(progressPercentage)}%
            </Typography>
          )}
        </Box>
        
        <LinearProgress
          variant="determinate"
          value={progressPercentage}
          sx={{
            height: 8,
            borderRadius: 4,
            backgroundColor: 'grey.200',
            '& .MuiLinearProgress-bar': {
              borderRadius: 4,
            },
          }}
        />
        
        <Box sx={{ mt: 1, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Typography variant="body2" color="text.secondary">
            Step {currentStep} of {totalSteps}
          </Typography>
          
          {completedSteps.length > 0 && (
            <Typography variant="body2" color="success.main">
              {completedSteps.length} completed
            </Typography>
          )}
        </Box>
      </CardContent>
    </Card>
  );
};

export default ProgressIndicator;