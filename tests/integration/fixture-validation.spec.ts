import { test, expect } from '@playwright/test';
import { FixtureLoader } from '../utils/fixture-loader';

test.describe('Test Fixture Validation', () => {
  test('all fixtures are valid and complete', async () => {
    const validation = FixtureLoader.validateFixtures();
    
    if (!validation.valid) {
      console.log('Fixture validation errors:', validation.errors);
    }
    
    expect(validation.valid).toBe(true);
    expect(validation.errors).toHaveLength(0);
  });

  test('can load job description fixtures', async () => {
    const jobs = FixtureLoader.loadAllJobDescriptions();
    
    expect(jobs.length).toBeGreaterThanOrEqual(3);
    
    // Test specific job descriptions exist
    const softwareJob = FixtureLoader.loadJobDescription('software-engineer-fullstack.json');
    expect(softwareJob.title).toContain('Software Engineer');
    expect(softwareJob.skills).toContain('JavaScript');
    
    const dataJob = FixtureLoader.loadJobDescription('data-scientist-ml.json');
    expect(dataJob.title).toContain('Data Scientist');
    expect(dataJob.skills).toContain('Python');
  });

  test('can load resume fixtures', async () => {
    const resumes = FixtureLoader.loadAllResumeData();
    
    expect(resumes.length).toBeGreaterThanOrEqual(2);
    
    // Test specific resumes exist
    const johnResume = FixtureLoader.loadResumeData('john-doe-software-engineer.json');
    expect(johnResume.personal_info.full_name).toBe('John Doe');
    expect(johnResume.skills.programming_languages).toContain('JavaScript');
    
    const janeResume = FixtureLoader.loadResumeData('jane-smith-data-scientist.json');
    expect(janeResume.personal_info.full_name).toBe('Dr. Jane Smith');
    expect(janeResume.skills.programming_languages).toContain('Python');
  });

  test('can load LLM response fixtures', async () => {
    const skillsAnalysis = FixtureLoader.loadLLMResponses('skills-analysis.json');
    
    expect(skillsAnalysis.openai_response).toBeDefined();
    expect(skillsAnalysis.anthropic_response).toBeDefined();
    
    // Validate structure
    expect(skillsAnalysis.openai_response.response.matched_skills).toBeDefined();
    expect(skillsAnalysis.openai_response.response.missing_skills).toBeDefined();
    expect(skillsAnalysis.openai_response.cost_usd).toBeGreaterThan(0);
    
    const experienceOpt = FixtureLoader.loadLLMResponses('experience-optimization.json');
    expect(experienceOpt.optimized_responses.openai).toBeDefined();
    expect(experienceOpt.optimized_responses.anthropic).toBeDefined();
  });

  test('can load database fixtures', async () => {
    const users = FixtureLoader.loadDatabaseUsers();
    
    expect(users.length).toBeGreaterThanOrEqual(3);
    
    // Validate user structure
    users.forEach(user => {
      expect(user.id).toBeDefined();
      expect(user.email).toContain('@');
      expect(user.profile.first_name).toBeDefined();
      expect(user.profile.last_name).toBeDefined();
    });
  });

  test('random fixture selection works', async () => {
    const randomJob = FixtureLoader.getRandomJobDescription();
    expect(randomJob.id).toBeDefined();
    expect(randomJob.title).toBeDefined();
    
    const randomResume = FixtureLoader.getRandomResumeData();
    expect(randomResume.id).toBeDefined();
    expect(randomResume.personal_info.full_name).toBeDefined();
  });

  test('can create test users', async () => {
    const testUser = FixtureLoader.createTestUser();
    expect(testUser.id).toContain('test-user-');
    expect(testUser.email).toContain('@example.com');
    expect(testUser.profile.first_name).toBe('Test');
    
    // Test with overrides
    const customUser = FixtureLoader.createTestUser({
      profile: {
        first_name: 'Custom',
        last_name: 'User',
        phone: '+1-555-111-2222',
        location: 'Custom City, CC'
      }
    });
    expect(customUser.profile.first_name).toBe('Custom');
    expect(customUser.profile.phone).toBe('+1-555-111-2222');
  });

  test('fixture data has expected complexity levels', async () => {
    const resumes = FixtureLoader.loadAllResumeData();
    
    // Check we have different complexity levels
    const complexityScores = resumes.map(r => r.metadata.complexity_score);
    expect(Math.max(...complexityScores)).toBeGreaterThan(8);
    expect(Math.min(...complexityScores)).toBeLessThan(9);
    
    // Check experience years vary
    const experienceYears = resumes.map(r => r.metadata.total_experience_years);
    expect(Math.max(...experienceYears)).toBeGreaterThan(5);
    expect(Math.min(...experienceYears)).toBeGreaterThan(0);
  });

  test('fixtures load within performance requirements', async ({ page }) => {
    const startTime = Date.now();
    
    // Load all fixtures
    const jobs = FixtureLoader.loadAllJobDescriptions();
    const resumes = FixtureLoader.loadAllResumeData();
    const users = FixtureLoader.loadDatabaseUsers();
    
    const loadTime = Date.now() - startTime;
    
    // Should load all fixtures within 2 seconds as specified in requirements
    expect(loadTime).toBeLessThan(2000);
    
    // Verify we actually loaded data
    expect(jobs.length).toBeGreaterThan(0);
    expect(resumes.length).toBeGreaterThan(0);
    expect(users.length).toBeGreaterThan(0);
  });
});