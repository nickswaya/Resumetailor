// Core types for the resume builder application

export interface ResumeData {
  id?: string;
  personal_info: PersonalInfo;
  experience: WorkExperience[];
  education: Education[];
  skills: Skill[];
  certifications?: Certification[];
  projects?: Project[];
  summary?: string;
}

export interface PersonalInfo {
  name: string;
  email: string;
  phone: string;
  location?: string;
  linkedin?: string;
  github?: string;
  website?: string;
}

export interface WorkExperience {
  id?: string;
  company: string;
  position: string;
  start_date: string;
  end_date?: string;
  current: boolean;
  description: string;
  achievements: string[];
}

export interface Education {
  id?: string;
  institution: string;
  degree: string;
  field_of_study?: string;
  start_date: string;
  end_date?: string;
  gpa?: number;
}

export interface Skill {
  id?: string;
  name: string;
  category: SkillCategory;
  proficiency: SkillLevel;
  years_experience?: number;
}

export enum SkillCategory {
  TECHNICAL = 'technical',
  SOFT = 'soft',
  LANGUAGE = 'language',
  CERTIFICATION = 'certification'
}

export enum SkillLevel {
  BEGINNER = 'beginner',
  INTERMEDIATE = 'intermediate',
  ADVANCED = 'advanced',
  EXPERT = 'expert'
}

export interface Certification {
  id?: string;
  name: string;
  issuer: string;
  date_obtained: string;
  expiry_date?: string;
  credential_id?: string;
}

export interface Project {
  id?: string;
  name: string;
  description: string;
  technologies: string[];
  start_date?: string;
  end_date?: string;
  url?: string;
  github?: string;
}

export interface JobDescription {
  id?: string;
  title: string;
  company: string;
  description: string;
  requirements: string[];
  preferred_qualifications?: string[];
  location?: string;
  salary_range?: string;
  url?: string;
}

export interface Template {
  id: string;
  name: string;
  description: string;
  category: TemplateCategory;
  industry?: string[];
  preview_url?: string;
  thumbnail_url?: string;
  features: string[];
}

export enum TemplateCategory {
  MODERN = 'modern',
  CLASSIC = 'classic',
  CREATIVE = 'creative',
  MINIMAL = 'minimal',
  EXECUTIVE = 'executive'
}

export interface GapAnalysis {
  missing_skills: Skill[];
  skill_gaps: SkillGap[];
  recommendations: string[];
  experience_gaps: ExperienceGap[];
  overall_score: number;
}

export interface SkillGap {
  required_skill: string;
  current_level: SkillLevel;
  required_level: SkillLevel;
  priority: Priority;
  suggestions: string[];
}

export interface ExperienceGap {
  area: string;
  description: string;
  priority: Priority;
  suggestions: string[];
}

export enum Priority {
  LOW = 'low',
  MEDIUM = 'medium',
  HIGH = 'high',
  CRITICAL = 'critical'
}

export interface QuestionnaireQuestion {
  id: string;
  category: QuestionCategory;
  type: QuestionType;
  question: string;
  description?: string;
  required: boolean;
  options?: string[];
  examples?: string[];
  validation?: ValidationRule;
}

export enum QuestionCategory {
  EXPERIENCE = 'experience',
  SKILLS = 'skills',
  ACHIEVEMENTS = 'achievements',
  CAREER_GOALS = 'career_goals',
  PREFERENCES = 'preferences'
}

export enum QuestionType {
  TEXT = 'text',
  TEXTAREA = 'textarea',
  SELECT = 'select',
  MULTISELECT = 'multiselect',
  BOOLEAN = 'boolean',
  RATING = 'rating',
  DATE = 'date'
}

export interface ValidationRule {
  required?: boolean;
  min_length?: number;
  max_length?: number;
  pattern?: string;
  custom_validator?: string;
}

export interface QuestionnaireResponse {
  question_id: string;
  value: any;
  confidence_level?: number;
}

export interface WorkflowSession {
  id: string;
  status: WorkflowStatus;
  resume_data?: ResumeData;
  job_description?: JobDescription;
  template_id?: string;
  gap_analysis?: GapAnalysis;
  questionnaire_responses?: QuestionnaireResponse[];
  generated_documents?: GeneratedDocument[];
  cost_summary?: CostSummary;
  created_at: string;
  updated_at: string;
}

export enum WorkflowStatus {
  INITIATED = 'initiated',
  RESUME_PARSED = 'resume_parsed',
  JOB_ANALYZED = 'job_analyzed',
  TEMPLATE_SELECTED = 'template_selected',
  GAPS_IDENTIFIED = 'gaps_identified',
  QUESTIONNAIRE_COMPLETED = 'questionnaire_completed',
  DOCUMENTS_GENERATED = 'documents_generated',
  COMPLETED = 'completed',
  ERROR = 'error'
}

export interface GeneratedDocument {
  id: string;
  type: DocumentType;
  format: DocumentFormat;
  url: string;
  filename: string;
  size: number;
  created_at: string;
}

export enum DocumentType {
  RESUME = 'resume',
  COVER_LETTER = 'cover_letter'
}

export enum DocumentFormat {
  PDF = 'pdf',
  DOCX = 'docx'
}

export interface CostSummary {
  session_id: string;
  total_cost: number;
  cost_breakdown: CostBreakdownItem[];
  estimated_cost?: number;
  cost_limit?: number;
  currency: string;
}

export interface CostBreakdownItem {
  component: string;
  operation: string;
  provider: string;
  model?: string;
  input_tokens?: number;
  output_tokens?: number;
  cost: number;
  timestamp: string;
}

// UI State types
export interface UploadProgress {
  file: File;
  progress: number;
  status: UploadStatus;
  error?: string;
}

export enum UploadStatus {
  IDLE = 'idle',
  UPLOADING = 'uploading',
  PROCESSING = 'processing',
  SUCCESS = 'success',
  ERROR = 'error'
}

export interface FormValidation {
  isValid: boolean;
  errors: Record<string, string>;
  touched: Record<string, boolean>;
}

export interface StepperState {
  currentStep: number;
  completedSteps: number[];
  steps: WorkflowStep[];
}

export interface WorkflowStep {
  id: number;
  label: string;
  description: string;
  path: string;
  required: boolean;
  completed: boolean;
}