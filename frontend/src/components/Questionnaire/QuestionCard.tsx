import React from 'react';
import {
  Card,
  CardContent,
  Typography,
  TextField,
  FormControl,
  FormLabel,
  RadioGroup,
  FormControlLabel,
  Radio,
  Checkbox,
  Select,
  MenuItem,
  Rating,
  Box,
  Chip,
  Alert,
  ListItemText,
  OutlinedInput,
} from '@mui/material';
import { HelpOutline as HelpIcon } from '@mui/icons-material';
import { QuestionnaireQuestion, QuestionType, QuestionnaireResponse } from '../../types';

interface QuestionCardProps {
  question: QuestionnaireQuestion;
  response?: QuestionnaireResponse;
  onResponseChange: (questionId: string, value: any) => void;
  error?: string;
}

const QuestionCard: React.FC<QuestionCardProps> = ({
  question,
  response,
  onResponseChange,
  error,
}) => {
  const handleValueChange = (value: any) => {
    onResponseChange(question.id, value);
  };

  const renderQuestionInput = () => {
    switch (question.type) {
      case QuestionType.TEXT:
        return (
          <TextField
            fullWidth
            value={response?.value || ''}
            onChange={(e) => handleValueChange(e.target.value)}
            placeholder="Enter your answer..."
            error={!!error}
            helperText={error}
            variant="outlined"
          />
        );

      case QuestionType.TEXTAREA:
        return (
          <TextField
            fullWidth
            multiline
            rows={4}
            value={response?.value || ''}
            onChange={(e) => handleValueChange(e.target.value)}
            placeholder="Enter your detailed answer..."
            error={!!error}
            helperText={error}
            variant="outlined"
          />
        );

      case QuestionType.SELECT:
        return (
          <FormControl fullWidth error={!!error}>
            <Select
              value={response?.value || ''}
              onChange={(e) => handleValueChange(e.target.value)}
              displayEmpty
            >
              <MenuItem value="" disabled>
                <em>Please select an option</em>
              </MenuItem>
              {question.options?.map((option, index) => (
                <MenuItem key={index} value={option}>
                  {option}
                </MenuItem>
              ))}
            </Select>
            {error && (
              <Typography variant="caption" color="error" sx={{ mt: 0.5, ml: 1.5 }}>
                {error}
              </Typography>
            )}
          </FormControl>
        );

      case QuestionType.MULTISELECT:
        return (
          <FormControl fullWidth error={!!error}>
            <Select
              multiple
              value={response?.value || []}
              onChange={(e) => handleValueChange(e.target.value)}
              input={<OutlinedInput />}
              renderValue={(selected) => (
                <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
                  {(selected as string[]).map((value) => (
                    <Chip key={value} label={value} size="small" />
                  ))}
                </Box>
              )}
            >
              {question.options?.map((option) => (
                <MenuItem key={option} value={option}>
                  <Checkbox checked={(response?.value || []).includes(option)} />
                  <ListItemText primary={option} />
                </MenuItem>
              ))}
            </Select>
            {error && (
              <Typography variant="caption" color="error" sx={{ mt: 0.5, ml: 1.5 }}>
                {error}
              </Typography>
            )}
          </FormControl>
        );

      case QuestionType.BOOLEAN:
        return (
          <FormControl component="fieldset" error={!!error}>
            <RadioGroup
              value={response?.value?.toString() || ''}
              onChange={(e) => handleValueChange(e.target.value === 'true')}
              row
            >
              <FormControlLabel value="true" control={<Radio />} label="Yes" />
              <FormControlLabel value="false" control={<Radio />} label="No" />
            </RadioGroup>
            {error && (
              <Typography variant="caption" color="error">
                {error}
              </Typography>
            )}
          </FormControl>
        );

      case QuestionType.RATING:
        return (
          <Box>
            <Rating
              value={response?.value || 0}
              onChange={(_, newValue) => handleValueChange(newValue)}
              max={5}
              size="large"
            />
            {error && (
              <Typography variant="caption" color="error" display="block" sx={{ mt: 0.5 }}>
                {error}
              </Typography>
            )}
          </Box>
        );

      case QuestionType.DATE:
        return (
          <TextField
            fullWidth
            type="date"
            value={response?.value || ''}
            onChange={(e) => handleValueChange(e.target.value)}
            error={!!error}
            helperText={error}
            InputLabelProps={{
              shrink: true,
            }}
          />
        );

      default:
        return (
          <TextField
            fullWidth
            value={response?.value || ''}
            onChange={(e) => handleValueChange(e.target.value)}
            error={!!error}
            helperText={error}
          />
        );
    }
  };

  return (
    <Card sx={{ mb: 3 }}>
      <CardContent>
        <Box sx={{ mb: 2 }}>
          <Box sx={{ display: 'flex', alignItems: 'flex-start', mb: 1 }}>
            <Typography variant="h6" sx={{ flexGrow: 1, pr: 2 }}>
              {question.question}
              {question.required && (
                <Typography component="span" color="error.main">
                  *
                </Typography>
              )}
            </Typography>
            {question.description && (
              <HelpIcon
                color="action"
                fontSize="small"
                titleAccess={question.description}
              />
            )}
          </Box>
          
          {question.description && (
            <Typography variant="body2" color="text.secondary" paragraph>
              {question.description}
            </Typography>
          )}
        </Box>

        {renderQuestionInput()}

        {question.examples && question.examples.length > 0 && (
          <Box sx={{ mt: 2 }}>
            <Alert severity="info">
              <Typography variant="body2" gutterBottom>
                <strong>Examples:</strong>
              </Typography>
              <Box component="ul" sx={{ pl: 2, m: 0 }}>
                {question.examples.map((example, index) => (
                  <Typography component="li" variant="body2" key={index}>
                    {example}
                  </Typography>
                ))}
              </Box>
            </Alert>
          </Box>
        )}
      </CardContent>
    </Card>
  );
};

export default QuestionCard;