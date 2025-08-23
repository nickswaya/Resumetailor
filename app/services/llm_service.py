from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
import json
from datetime import datetime

from app.database.database import get_db
from app.models.cost_log import CostLog
from app.models.session import Session as UserSession
from .llm_providers import LLMProviderManager, LLMResponse, LLMRole


class LLMService:
    """Service layer for LLM operations with database integration"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.provider_manager = LLMProviderManager(config_path)
    
    async def generate_text(
        self,
        prompt: str,
        role: LLMRole = LLMRole.GENERATOR,
        session_id: Optional[str] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        db: Optional[Session] = None,
        **kwargs
    ) -> LLMResponse:
        """Generate text and log costs to database"""
        
        # Generate text using provider manager
        response = await self.provider_manager.generate(
            prompt=prompt,
            role=role,
            provider=provider,
            model=model,
            session_id=session_id,
            system_prompt=system_prompt,
            **kwargs
        )
        
        # Log to database if session_id and db provided
        if session_id and db:
            await self._log_cost_to_db(db, session_id, response, prompt, system_prompt, role)
        
        return response
    
    async def _log_cost_to_db(
        self,
        db: Session,
        session_id: str,
        response: LLMResponse,
        prompt: str,
        system_prompt: Optional[str],
        role: LLMRole
    ) -> None:
        """Log cost information to database"""
        try:
            # Get or create user session
            user_session = db.query(UserSession).filter(
                UserSession.session_id == session_id
            ).first()
            
            if not user_session:
                # This shouldn't happen in normal flow, but handle gracefully
                return
            
            # Create cost log entry
            cost_log = CostLog(
                session_id=user_session.id,
                service_provider=response.provider,
                operation_type=role.value,
                model_used=response.model,
                input_tokens=response.input_tokens,
                output_tokens=response.output_tokens,
                total_tokens=response.total_tokens,
                cost_per_input_token=self._get_input_cost_per_token(response),
                cost_per_output_token=self._get_output_cost_per_token(response),
                total_cost=response.cost,
                request_details=json.dumps({
                    "prompt_length": len(prompt),
                    "system_prompt": system_prompt,
                    "role": role.value,
                    "response_time": response.response_time
                }),
                response_details=json.dumps({
                    "content_length": len(response.content),
                    "metadata": response.metadata
                })
            )
            
            db.add(cost_log)
            
            # Update session total cost
            user_session.total_cost = (user_session.total_cost or 0.0) + response.cost
            
            db.commit()
            
        except Exception as e:
            db.rollback()
            # Log error but don't fail the main operation
            print(f"Failed to log cost to database: {e}")
    
    def _get_input_cost_per_token(self, response: LLMResponse) -> float:
        """Get input cost per token from response"""
        try:
            provider = self.provider_manager.providers.get(response.provider)
            if provider:
                cost_info = provider.get_cost_info(response.model)
                return cost_info.input_cost_per_token
        except Exception:
            pass
        return 0.0
    
    def _get_output_cost_per_token(self, response: LLMResponse) -> float:
        """Get output cost per token from response"""
        try:
            provider = self.provider_manager.providers.get(response.provider)
            if provider:
                cost_info = provider.get_cost_info(response.model)
                return cost_info.output_cost_per_token
        except Exception:
            pass
        return 0.0
    
    async def analyze_job_description(
        self,
        job_description: str,
        session_id: str,
        db: Session
    ) -> Dict[str, Any]:
        """Analyze job description to extract skills and requirements"""
        
        system_prompt = """
        You are an expert job description analyzer. Extract key information from the provided job description.
        
        Return a JSON object with the following structure:
        {
            "skills": ["skill1", "skill2", ...],
            "experience_level": "entry|mid|senior",
            "key_requirements": ["requirement1", "requirement2", ...],
            "nice_to_have": ["item1", "item2", ...],
            "company_info": {
                "industry": "industry_name",
                "size": "startup|small|medium|large|enterprise"
            }
        }
        """
        
        prompt = f"Analyze this job description:\n\n{job_description}"
        
        response = await self.generate_text(
            prompt=prompt,
            role=LLMRole.ANALYZER,
            session_id=session_id,
            system_prompt=system_prompt,
            db=db,
            temperature=0.3
        )
        
        try:
            return json.loads(response.content)
        except json.JSONDecodeError:
            # Fallback if response is not valid JSON
            return {
                "skills": [],
                "experience_level": "unknown",
                "key_requirements": [],
                "nice_to_have": [],
                "company_info": {"industry": "unknown", "size": "unknown"},
                "raw_analysis": response.content
            }
    
    async def generate_tailored_content(
        self,
        original_content: str,
        job_analysis: Dict[str, Any],
        session_id: str,
        db: Session,
        content_type: str = "resume"
    ) -> str:
        """Generate tailored resume content based on job analysis"""
        
        system_prompt = f"""
        You are an expert resume writer. Tailor the provided {content_type} content to match the job requirements.
        
        Guidelines:
        - Emphasize skills and experience that match the job requirements
        - Use keywords from the job description naturally
        - Maintain the original structure and formatting
        - Keep the content truthful and accurate
        - Optimize for ATS (Applicant Tracking Systems)
        """
        
        skills_text = ", ".join(job_analysis.get("skills", []))
        requirements_text = "\n".join(f"- {req}" for req in job_analysis.get("key_requirements", []))
        
        prompt = f"""
        Job Skills Required: {skills_text}
        
        Key Requirements:
        {requirements_text}
        
        Original {content_type} content to tailor:
        {original_content}
        
        Please provide a tailored version that better matches the job requirements.
        """
        
        response = await self.generate_text(
            prompt=prompt,
            role=LLMRole.GENERATOR,
            session_id=session_id,
            system_prompt=system_prompt,
            db=db,
            temperature=0.7,
            max_tokens=4000
        )
        
        return response.content
    
    async def review_content(
        self,
        content: str,
        job_analysis: Dict[str, Any],
        session_id: str,
        db: Session
    ) -> Dict[str, Any]:
        """Review tailored content for quality and job match"""
        
        system_prompt = """
        You are an expert resume reviewer. Analyze the provided resume content against the job requirements.
        
        Return a JSON object with the following structure:
        {
            "score": 85,
            "strengths": ["strength1", "strength2", ...],
            "improvements": ["improvement1", "improvement2", ...],
            "keyword_match": 75,
            "suggestions": ["suggestion1", "suggestion2", ...]
        }
        """
        
        skills_text = ", ".join(job_analysis.get("skills", []))
        requirements_text = "\n".join(job_analysis.get("key_requirements", []))
        
        prompt = f"""
        Job Requirements:
        Skills: {skills_text}
        Requirements: {requirements_text}
        
        Resume content to review:
        {content}
        
        Provide a detailed review and scoring.
        """
        
        response = await self.generate_text(
            prompt=prompt,
            role=LLMRole.REVIEWER,
            session_id=session_id,
            system_prompt=system_prompt,
            db=db,
            temperature=0.2
        )
        
        try:
            return json.loads(response.content)
        except json.JSONDecodeError:
            return {
                "score": 0,
                "strengths": [],
                "improvements": [],
                "keyword_match": 0,
                "suggestions": [],
                "raw_review": response.content
            }
    
    async def get_provider_status(self) -> Dict[str, Any]:
        """Get status of all LLM providers"""
        return await self.provider_manager.get_provider_status()
    
    def get_cost_summary(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        """Get cost summary from provider manager"""
        return self.provider_manager.get_cost_summary(session_id)


# Global service instance
llm_service = LLMService()