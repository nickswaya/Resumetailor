# LLM Provider Abstraction Layer

## Overview

The LLM Provider Abstraction Layer provides a unified interface for multiple Large Language Model providers, enabling the resume tailoring system to use OpenAI, Anthropic, Google, and xAI models interchangeably with automatic fallback, cost tracking, and rate limiting.

## Features

- **Multi-Provider Support**: OpenAI, Anthropic, Google AI, and xAI
- **Automatic Fallback**: Seamlessly switch between providers if one fails
- **Cost Tracking**: Real-time cost calculation and budget management
- **Rate Limiting**: Prevent API quota exhaustion
- **Role-Based Model Selection**: Different models for analysis, generation, and review
- **Configuration Management**: YAML-based provider and model configuration
- **Retry Logic**: Exponential backoff for transient failures
- **Database Integration**: Automatic cost logging to database

## Architecture

```
┌─────────────────────┐
│   LLMService        │  ← High-level service interface
└─────────────────────┘
           │
┌─────────────────────┐
│ LLMProviderManager  │  ← Provider orchestration & fallback
└─────────────────────┘
           │
┌─────────────────────┐
│  BaseLLMProvider    │  ← Abstract base class
└─────────────────────┘
           │
┌──────────┬──────────┬──────────┬──────────┐
│ OpenAI   │Anthropic │ Google   │   xAI    │  ← Concrete providers
│Provider  │Provider  │Provider  │Provider  │
└──────────┴──────────┴──────────┴──────────┘
```

## Quick Start

### 1. Configuration

Create a `.env` file with your API keys:

```bash
OPENAI_API_KEY=your_openai_key_here
ANTHROPIC_API_KEY=your_anthropic_key_here
GOOGLE_API_KEY=your_google_key_here
XAI_API_KEY=your_xai_key_here
```

### 2. Basic Usage

```python
from app.services.llm_service import LLMService
from app.services.llm_providers import LLMRole

# Initialize service
llm_service = LLMService()

# Generate text with automatic provider selection
response = await llm_service.generate_text(
    prompt="Analyze this job description...",
    role=LLMRole.ANALYZER,
    session_id="user-session-123"
)

print(f"Response: {response.content}")
print(f"Cost: ${response.cost:.6f}")
print(f"Provider: {response.provider}")
```

### 3. Job Analysis Example

```python
# Analyze a job description
job_analysis = await llm_service.analyze_job_description(
    job_description="We are looking for a Python developer...",
    session_id="session-123",
    db=database_session
)

# Returns structured data:
# {
#   "skills": ["Python", "FastAPI", "PostgreSQL"],
#   "experience_level": "mid",
#   "key_requirements": [...],
#   "company_info": {...}
# }
```

## Provider Configuration

Edit `config/llm_providers.yaml` to customize provider settings:

```yaml
providers:
  openai:
    enabled: true
    rate_limit_per_minute: 100
    role_models:
      analyzer: gpt-4o
      generator: gpt-4o-mini
      reviewer: gpt-4-turbo

  anthropic:
    enabled: true
    rate_limit_per_minute: 100
    role_models:
      analyzer: claude-3-5-sonnet-20241022
      generator: claude-3-5-haiku-20241022
      reviewer: claude-3-5-sonnet-20241022

fallback_order:
  - openai
  - anthropic
  - google
  - xai

cost_limits:
  daily_limit: 10.0    # $10 per day
  session_limit: 1.0   # $1 per session
```

## Roles and Models

### Analyzer Role
- **Purpose**: Extract skills and requirements from job descriptions
- **Recommended Models**: GPT-4o, Claude-3.5-Sonnet
- **Settings**: Low temperature (0.3) for consistency

### Generator Role
- **Purpose**: Create tailored resume content
- **Recommended Models**: GPT-4o-mini, Claude-3.5-Haiku
- **Settings**: Medium temperature (0.7) for creativity

### Reviewer Role
- **Purpose**: Evaluate and score generated content
- **Recommended Models**: GPT-4-Turbo, Claude-3.5-Sonnet
- **Settings**: Low temperature (0.2) for objectivity

## Direct Provider Usage

```python
from app.services.llm_providers import OpenAIProvider, LLMRole

# Initialize provider directly
provider = OpenAIProvider("your-api-key")

# Get model information
limits = provider.get_token_limits("gpt-4o")
cost_info = provider.get_cost_info("gpt-4o")

# Generate text
response = await provider.generate(
    prompt="Hello, world!",
    model="gpt-4o-mini",
    max_tokens=100
)
```

## Cost Tracking

### Real-time Cost Calculation
- Token-based pricing for all providers
- Separate input/output token costs
- Automatic cost accumulation per session

### Cost Monitoring
```python
# Get cost summary
summary = llm_service.get_cost_summary("session-123")
# Returns:
# {
#   "session_cost": 0.25,
#   "daily_cost": 2.50,
#   "provider_breakdown": {...}
# }

# Check provider status
status = await llm_service.get_provider_status()
# Returns availability and rate limit info for each provider
```

### Database Integration
Cost logs are automatically saved to the `cost_logs` table:

```sql
SELECT service_provider, model_used, total_cost, total_tokens
FROM cost_logs 
WHERE session_id = 123
ORDER BY created_at DESC;
```

## Error Handling and Fallbacks

### Automatic Fallback
1. Try primary provider for the role
2. If fails, try next provider in fallback order
3. Continue until successful or all providers exhausted
4. Raise exception only if all providers fail

### Retry Logic
- Exponential backoff: 1s, 2s, 4s delays
- Rate limit respect: Wait when limits hit
- Configurable retry attempts (default: 3)

### Error Types Handled
- API rate limits
- Network timeouts
- Invalid API keys
- Model unavailability
- Token limit exceeded

## Provider-Specific Details

### OpenAI
- **Models**: GPT-4, GPT-4-Turbo, GPT-4o, GPT-4o-mini, GPT-3.5-Turbo
- **Token Counting**: tiktoken library
- **Rate Limits**: 100 requests/minute (configurable)
- **Pricing**: $0.03-0.06/1K tokens (varies by model)

### Anthropic
- **Models**: Claude-3.5-Sonnet, Claude-3.5-Haiku, Claude-3-Opus
- **Token Counting**: Built-in API or estimation
- **Rate Limits**: 100 requests/minute (configurable)
- **Pricing**: $0.25-75/million tokens (varies by model)

### Google AI
- **Models**: Gemini-1.5-Pro, Gemini-1.5-Flash, Gemini-1.0-Pro
- **Token Counting**: Built-in API
- **Rate Limits**: 100 requests/minute (configurable)
- **Pricing**: $0.075-5/million tokens (varies by model)

### xAI
- **Models**: Grok-Beta, Grok-Vision-Beta
- **Token Counting**: Estimation (API not available)
- **Rate Limits**: 100 requests/minute (configurable)
- **Pricing**: Estimated based on similar models

## Testing

### Unit Tests
Run provider unit tests:
```bash
pytest tests/unit/test_llm_providers.py -v
```

### Integration Tests
Run service integration tests:
```bash
pytest tests/integration/test_llm_service.py -v
```

### Demo Script
Run the demonstration:
```bash
python examples/llm_provider_demo.py
```

## Best Practices

### Cost Optimization
1. Use appropriate models for each role (don't use GPT-4 for simple tasks)
2. Set reasonable token limits
3. Monitor daily/session cost limits
4. Use cost-effective models like GPT-4o-mini for generation

### Performance
1. Enable multiple providers for better availability
2. Set appropriate rate limits
3. Use caching where possible
4. Monitor response times

### Reliability
1. Always configure fallback providers
2. Handle errors gracefully
3. Log important events
4. Monitor provider status

### Security
1. Store API keys securely (environment variables)
2. Never log API keys or sensitive data
3. Use rate limiting to prevent abuse
4. Validate all inputs

## Troubleshooting

### Common Issues

**No providers available**
```python
# Check provider status
status = await llm_service.get_provider_status()
print(status)
```

**High costs**
```python
# Check cost breakdown
summary = llm_service.get_cost_summary()
print(f"Daily cost: ${summary['daily_cost']}")
```

**Rate limit errors**
- Check rate_limit_per_minute in config
- Verify you're not making too many concurrent requests
- Consider upgrading API plan

**Token limit exceeded**
- Reduce max_tokens parameter
- Split large prompts into smaller chunks
- Use models with larger context windows

### Logging

Enable debug logging to see detailed provider activity:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## API Reference

### LLMService

#### `generate_text(prompt, role, session_id, provider=None, model=None, **kwargs)`
Generate text using the best available provider.

#### `analyze_job_description(job_description, session_id, db)`
Extract structured information from job descriptions.

#### `generate_tailored_content(original_content, job_analysis, session_id, db)`
Create tailored resume content based on job requirements.

#### `review_content(content, job_analysis, session_id, db)`
Review and score tailored content quality.

### LLMProviderManager

#### `generate(prompt, role, provider=None, model=None, session_id=None, **kwargs)`
Core text generation with fallback logic.

#### `get_provider_status()`
Get real-time status of all configured providers.

### BaseLLMProvider

#### `generate(prompt, model, max_tokens=None, temperature=0.7, **kwargs)`
Abstract method implemented by all providers.

#### `get_token_limits(model)`
Get token limits for a specific model.

#### `get_cost_info(model)`
Get pricing information for a specific model.

#### `count_tokens(text, model)`
Count tokens in text for a specific model.

## Contributing

### Adding New Providers

1. Create new provider class inheriting from `BaseLLMProvider`
2. Implement all abstract methods
3. Add to `manager.py` provider_classes mapping
4. Update configuration schema
5. Add unit tests
6. Update documentation

### Example Provider Template

```python
class NewProvider(BaseLLMProvider):
    @property
    def provider_name(self) -> str:
        return "newprovider"
    
    @property 
    def supported_models(self) -> List[str]:
        return ["model1", "model2"]
    
    async def generate(self, prompt, model, **kwargs) -> LLMResponse:
        # Implementation here
        pass
    
    def get_token_limits(self, model) -> TokenLimits:
        # Implementation here
        pass
    
    # ... other required methods
```

## License

This LLM Provider Abstraction Layer is part of the AI-Powered Resume Tailoring System and follows the same license terms.