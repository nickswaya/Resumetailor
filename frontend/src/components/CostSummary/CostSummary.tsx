import React, { useState } from 'react';
import {
  Card,
  CardContent,
  Typography,
  Box,
  Chip,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Collapse,
  IconButton,
  Alert,
  LinearProgress,
} from '@mui/material';
import {
  ExpandMore as ExpandIcon,
  ExpandLess as CollapseIcon,
  MonetizationOn as CostIcon,
  Timeline as TrendIcon,
} from '@mui/icons-material';
import { CostSummary as CostSummaryType, CostBreakdownItem } from '../../types';

interface CostSummaryProps {
  costSummary: CostSummaryType;
  showDetails?: boolean;
  compact?: boolean;
}

const CostSummary: React.FC<CostSummaryProps> = ({
  costSummary,
  showDetails = true,
  compact = false,
}) => {
  const [expanded, setExpanded] = useState(false);

  const formatCurrency = (amount: number, currency: string = 'USD') => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: currency,
      minimumFractionDigits: 4,
    }).format(amount);
  };

  const formatTokenCount = (tokens: number) => {
    if (tokens >= 1000000) {
      return `${(tokens / 1000000).toFixed(1)}M`;
    } else if (tokens >= 1000) {
      return `${(tokens / 1000).toFixed(1)}K`;
    }
    return tokens.toString();
  };

  const getComponentColor = (component: string) => {
    const colorMap: Record<string, string> = {
      'resume_parser': '#4caf50',
      'gap_identifier': '#2196f3',
      'experience_optimizer': '#ff9800',
      'cover_letter_agent': '#9c27b0',
      'quality_assurance': '#f44336',
      'document_generator': '#607d8b',
    };
    return colorMap[component] || '#757575';
  };

  const groupedCosts = costSummary.cost_breakdown.reduce((acc, item) => {
    const key = `${item.component}-${item.provider}`;
    if (!acc[key]) {
      acc[key] = {
        component: item.component,
        provider: item.provider,
        model: item.model,
        total_cost: 0,
        total_input_tokens: 0,
        total_output_tokens: 0,
        operations: 0,
      };
    }
    acc[key].total_cost += item.cost;
    acc[key].total_input_tokens += item.input_tokens || 0;
    acc[key].total_output_tokens += item.output_tokens || 0;
    acc[key].operations += 1;
    return acc;
  }, {} as Record<string, any>);

  const costUtilization = costSummary.cost_limit 
    ? (costSummary.total_cost / costSummary.cost_limit) * 100
    : 0;

  if (compact) {
    return (
      <Card>
        <CardContent>
          <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <CostIcon color="primary" />
              <Typography variant="h6">
                Total Cost: {formatCurrency(costSummary.total_cost, costSummary.currency)}
              </Typography>
            </Box>
            {costSummary.estimated_cost && (
              <Chip
                label={`Est: ${formatCurrency(costSummary.estimated_cost, costSummary.currency)}`}
                color="info"
                variant="outlined"
                size="small"
              />
            )}
          </Box>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardContent>
        <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2 }}>
          <Typography variant="h5" sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <CostIcon color="primary" />
            Cost Summary
          </Typography>
          {showDetails && (
            <IconButton onClick={() => setExpanded(!expanded)}>
              {expanded ? <CollapseIcon /> : <ExpandIcon />}
            </IconButton>
          )}
        </Box>

        {/* Summary Cards */}
        <Box sx={{ display: 'flex', gap: 2, mb: 3, flexWrap: 'wrap' }}>
          <Card variant="outlined" sx={{ flex: 1, minWidth: 200 }}>
            <CardContent sx={{ p: 2 }}>
              <Typography color="text.secondary" gutterBottom>
                Total Cost
              </Typography>
              <Typography variant="h4" color="primary">
                {formatCurrency(costSummary.total_cost, costSummary.currency)}
              </Typography>
            </CardContent>
          </Card>

          {costSummary.estimated_cost && (
            <Card variant="outlined" sx={{ flex: 1, minWidth: 200 }}>
              <CardContent sx={{ p: 2 }}>
                <Typography color="text.secondary" gutterBottom>
                  Estimated Cost
                </Typography>
                <Typography variant="h4" color="text.secondary">
                  {formatCurrency(costSummary.estimated_cost, costSummary.currency)}
                </Typography>
                <Typography variant="body2" color={
                  costSummary.total_cost <= costSummary.estimated_cost ? 'success.main' : 'warning.main'
                }>
                  {costSummary.total_cost <= costSummary.estimated_cost ? 'Under budget' : 'Over budget'}
                </Typography>
              </CardContent>
            </Card>
          )}

          <Card variant="outlined" sx={{ flex: 1, minWidth: 200 }}>
            <CardContent sx={{ p: 2 }}>
              <Typography color="text.secondary" gutterBottom>
                Components Used
              </Typography>
              <Typography variant="h4">
                {Object.keys(groupedCosts).length}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                AI Services
              </Typography>
            </CardContent>
          </Card>
        </Box>

        {/* Cost Limit Progress */}
        {costSummary.cost_limit && (
          <Box sx={{ mb: 3 }}>
            <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 1 }}>
              <Typography variant="body2" color="text.secondary">
                Budget Utilization
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {costUtilization.toFixed(1)}%
              </Typography>
            </Box>
            <LinearProgress
              variant="determinate"
              value={Math.min(costUtilization, 100)}
              color={costUtilization > 90 ? 'error' : costUtilization > 70 ? 'warning' : 'primary'}
              sx={{ height: 8, borderRadius: 4 }}
            />
            <Typography variant="caption" color="text.secondary">
              Limit: {formatCurrency(costSummary.cost_limit, costSummary.currency)}
            </Typography>
          </Box>
        )}

        {/* Cost Breakdown by Component */}
        <Box sx={{ mb: 2 }}>
          <Typography variant="h6" gutterBottom>
            Cost by Component
          </Typography>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
            {Object.values(groupedCosts).map((group: any, index) => (
              <Chip
                key={index}
                label={`${group.component}: ${formatCurrency(group.total_cost, costSummary.currency)}`}
                sx={{
                  backgroundColor: `${getComponentColor(group.component)}20`,
                  border: `1px solid ${getComponentColor(group.component)}`,
                }}
              />
            ))}
          </Box>
        </Box>

        {costSummary.total_cost > (costSummary.estimated_cost || 0) && (
          <Alert severity="warning" sx={{ mb: 2 }}>
            Actual cost exceeded the initial estimate. This may be due to additional processing requirements.
          </Alert>
        )}

        {/* Detailed Breakdown */}
        <Collapse in={expanded}>
          <Box sx={{ mt: 2 }}>
            <Typography variant="h6" gutterBottom>
              Detailed Breakdown
            </Typography>
            <TableContainer component={Paper} variant="outlined">
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>Component</TableCell>
                    <TableCell>Provider</TableCell>
                    <TableCell>Model</TableCell>
                    <TableCell align="right">Input Tokens</TableCell>
                    <TableCell align="right">Output Tokens</TableCell>
                    <TableCell align="right">Cost</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {costSummary.cost_breakdown.map((item: CostBreakdownItem, index) => (
                    <TableRow key={index}>
                      <TableCell>
                        <Chip
                          label={item.component}
                          size="small"
                          sx={{
                            backgroundColor: `${getComponentColor(item.component)}20`,
                            border: `1px solid ${getComponentColor(item.component)}`,
                          }}
                        />
                      </TableCell>
                      <TableCell>{item.provider}</TableCell>
                      <TableCell>
                        <Typography variant="body2" color="text.secondary">
                          {item.model || 'N/A'}
                        </Typography>
                      </TableCell>
                      <TableCell align="right">
                        {item.input_tokens ? formatTokenCount(item.input_tokens) : '-'}
                      </TableCell>
                      <TableCell align="right">
                        {item.output_tokens ? formatTokenCount(item.output_tokens) : '-'}
                      </TableCell>
                      <TableCell align="right">
                        <Typography variant="body2" fontWeight="bold">
                          {formatCurrency(item.cost, costSummary.currency)}
                        </Typography>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>

            <Box sx={{ mt: 2, p: 2, backgroundColor: 'grey.50', borderRadius: 1 }}>
              <Typography variant="body2" color="text.secondary">
                <strong>Note:</strong> Costs are calculated based on actual token usage and provider pricing. 
                Some operations may not use tokens (e.g., document generation) and show zero token counts.
              </Typography>
            </Box>
          </Box>
        </Collapse>
      </CardContent>
    </Card>
  );
};

export default CostSummary;