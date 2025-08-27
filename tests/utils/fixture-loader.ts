import * as fs from 'fs';
import * as path from 'path';

export interface JobDescription {
  id: string;
  title: string;
  company: string;
  location: string;
  type: string;
  industry: string;
  description: string;
  requirements: {
    required: string[];
    preferred: string[];
  };
  skills: string[];
  experience_level: string;
  salary_range: string;
  benefits: string[];
}

export interface ResumeData {
  id: string;
  personal_info: {
    full_name: string;
    email: string;
    phone: string;
    location: string;
    linkedin?: string;
    github?: string;
    website?: string;
  };
  professional_summary: string;
  experience: Array<{
    title: string;
    company: string;
    location: string;
    start_date: string;
    end_date: string;
    duration: string;
    description: string;
    achievements: string[];
    technologies: string[];
  }>;
  education: Array<{
    degree: string;
    institution: string;
    location: string;
    graduation_date: string;
    gpa?: string;
  }>;
  skills: Record<string, string[]>;
  metadata: {
    created_at: string;
    updated_at: string;
    version: string;
    template: string;
    ats_optimized: boolean;
    total_experience_years: number;
    complexity_score: number;
  };
}

export interface DatabaseUser {
  id: string;
  email: string;
  created_at: string;
  updated_at: string;
  profile: {
    first_name: string;
    last_name: string;
    phone: string;
    location: string;
  };
  settings: Record<string, any>;
}

export interface LLMResponse {
  [provider: string]: {
    provider: string;
    model: string;
    response: any;
    usage: Record<string, number>;
    cost_usd: number;
  };
}

export class FixtureLoader {
  private static readonly FIXTURES_DIR = path.join(__dirname, '..', 'fixtures');

  /**
   * Load a specific job description fixture
   */
  static loadJobDescription(filename: string): JobDescription {
    const filePath = path.join(this.FIXTURES_DIR, 'job-descriptions', filename);
    if (!fs.existsSync(filePath)) {
      throw new Error(`Job description fixture not found: ${filename}`);
    }
    
    const content = fs.readFileSync(filePath, 'utf-8');
    return JSON.parse(content) as JobDescription;
  }

  /**
   * Load all job description fixtures
   */
  static loadAllJobDescriptions(): JobDescription[] {
    const jobDescDir = path.join(this.FIXTURES_DIR, 'job-descriptions');
    if (!fs.existsSync(jobDescDir)) {
      return [];
    }
    
    return fs.readdirSync(jobDescDir)
      .filter(file => file.endsWith('.json'))
      .map(file => this.loadJobDescription(file));
  }

  /**
   * Load a specific resume fixture
   */
  static loadResumeData(filename: string): ResumeData {
    const filePath = path.join(this.FIXTURES_DIR, 'resumes', filename);
    if (!fs.existsSync(filePath)) {
      throw new Error(`Resume fixture not found: ${filename}`);
    }
    
    const content = fs.readFileSync(filePath, 'utf-8');
    return JSON.parse(content) as ResumeData;
  }

  /**
   * Load all resume fixtures
   */
  static loadAllResumeData(): ResumeData[] {
    const resumesDir = path.join(this.FIXTURES_DIR, 'resumes');
    if (!fs.existsSync(resumesDir)) {
      return [];
    }
    
    return fs.readdirSync(resumesDir)
      .filter(file => file.endsWith('.json'))
      .map(file => this.loadResumeData(file));
  }

  /**
   * Load LLM response fixtures
   */
  static loadLLMResponses(filename: string): LLMResponse {
    const filePath = path.join(this.FIXTURES_DIR, 'llm-responses', filename);
    if (!fs.existsSync(filePath)) {
      throw new Error(`LLM response fixture not found: ${filename}`);
    }
    
    const content = fs.readFileSync(filePath, 'utf-8');
    return JSON.parse(content) as LLMResponse;
  }

  /**
   * Load database user fixtures
   */
  static loadDatabaseUsers(): DatabaseUser[] {
    const filePath = path.join(this.FIXTURES_DIR, 'database', 'users.json');
    if (!fs.existsSync(filePath)) {
      return [];
    }
    
    const content = fs.readFileSync(filePath, 'utf-8');
    return JSON.parse(content) as DatabaseUser[];
  }

  /**
   * Get a random job description for testing
   */
  static getRandomJobDescription(): JobDescription {
    const jobs = this.loadAllJobDescriptions();
    if (jobs.length === 0) {
      throw new Error('No job description fixtures available');
    }
    
    const randomIndex = Math.floor(Math.random() * jobs.length);
    return jobs[randomIndex];
  }

  /**
   * Get a random resume for testing
   */
  static getRandomResumeData(): ResumeData {
    const resumes = this.loadAllResumeData();
    if (resumes.length === 0) {
      throw new Error('No resume fixtures available');
    }
    
    const randomIndex = Math.floor(Math.random() * resumes.length);
    return resumes[randomIndex];
  }

  /**
   * Create a test database user
   */
  static createTestUser(overrides: Partial<DatabaseUser> = {}): DatabaseUser {
    const timestamp = new Date().toISOString();
    const defaultUser: DatabaseUser = {
      id: `test-user-${Date.now()}`,
      email: `test-${Date.now()}@example.com`,
      created_at: timestamp,
      updated_at: timestamp,
      profile: {
        first_name: 'Test',
        last_name: 'User',
        phone: '+1-555-000-0000',
        location: 'Test City, TC'
      },
      settings: {
        preferred_templates: ['modern'],
        notification_preferences: {
          email_updates: false,
          sms_updates: false
        }
      }
    };

    return { ...defaultUser, ...overrides };
  }

  /**
   * Validate fixture data integrity
   */
  static validateFixtures(): { valid: boolean; errors: string[] } {
    const errors: string[] = [];

    try {
      // Validate job descriptions
      const jobs = this.loadAllJobDescriptions();
      if (jobs.length < 3) {
        errors.push('Need at least 3 job description fixtures');
      }

      jobs.forEach((job, index) => {
        if (!job.id || !job.title || !job.company) {
          errors.push(`Job description ${index} missing required fields`);
        }
        if (!job.skills || job.skills.length === 0) {
          errors.push(`Job description ${index} missing skills array`);
        }
      });

      // Validate resumes
      const resumes = this.loadAllResumeData();
      if (resumes.length < 2) {
        errors.push('Need at least 2 resume fixtures');
      }

      resumes.forEach((resume, index) => {
        if (!resume.id || !resume.personal_info?.full_name) {
          errors.push(`Resume ${index} missing required fields`);
        }
        if (!resume.experience || resume.experience.length === 0) {
          errors.push(`Resume ${index} missing experience data`);
        }
      });

      // Validate database fixtures
      const users = this.loadDatabaseUsers();
      if (users.length < 2) {
        errors.push('Need at least 2 database user fixtures');
      }

    } catch (error) {
      errors.push(`Error validating fixtures: ${error.message}`);
    }

    return {
      valid: errors.length === 0,
      errors
    };
  }
}