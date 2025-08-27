export const sampleJobDescription = `
Software Engineer - Full Stack
Location: San Francisco, CA

About the Role:
We are looking for a Full Stack Software Engineer to join our team. You will be responsible for developing and maintaining web applications using modern technologies.

Required Skills:
- JavaScript/TypeScript
- React.js or similar frontend framework
- Node.js and Express.js
- SQL databases (PostgreSQL preferred)
- RESTful API design
- Git version control
- Agile development methodologies

Preferred Skills:
- Python programming
- AWS cloud services
- Docker containerization
- Test-driven development
- Redux state management
- Material-UI or similar component library

Requirements:
- Bachelor's degree in Computer Science or related field
- 3+ years of software development experience
- Strong problem-solving skills
- Excellent communication skills
- Experience with CI/CD pipelines

Benefits:
- Competitive salary
- Health insurance
- 401(k) matching
- Flexible work arrangements
- Professional development opportunities
`;

export const sampleResumeData = {
  personalInfo: {
    fullName: "John Doe",
    email: "john.doe@example.com",
    phone: "+1 (555) 123-4567",
    location: "San Francisco, CA",
    linkedin: "https://linkedin.com/in/johndoe",
    github: "https://github.com/johndoe"
  },
  summary: "Experienced Full Stack Developer with 5+ years of experience in web application development using JavaScript, React, and Node.js.",
  experience: [
    {
      title: "Senior Software Engineer",
      company: "Tech Corp",
      location: "San Francisco, CA",
      startDate: "2021-01",
      endDate: "present",
      description: "Led development of scalable web applications serving 100K+ users. Built REST APIs using Node.js and Express. Implemented frontend features using React and TypeScript."
    },
    {
      title: "Software Engineer",
      company: "StartupXYZ",
      location: "San Francisco, CA",
      startDate: "2019-06",
      endDate: "2020-12",
      description: "Developed full-stack web applications using JavaScript and Python. Worked with PostgreSQL databases and implemented CI/CD pipelines."
    }
  ],
  education: [
    {
      degree: "Bachelor of Science in Computer Science",
      institution: "UC Berkeley",
      location: "Berkeley, CA",
      graduationDate: "2019-05"
    }
  ],
  skills: [
    "JavaScript", "TypeScript", "React.js", "Node.js", "Python",
    "PostgreSQL", "MongoDB", "AWS", "Docker", "Git"
  ]
};

export const mockLLMResponses = {
  skillsMatch: {
    matchedSkills: ["JavaScript", "TypeScript", "React.js", "Node.js", "PostgreSQL"],
    missingSkills: ["Express.js", "Redux", "Material-UI"],
    matchPercentage: 75
  },
  experienceOptimization: {
    optimizedDescription: "Led development of scalable web applications serving 100K+ users using React.js and Node.js. Built RESTful APIs with Express.js and PostgreSQL. Implemented CI/CD pipelines and automated testing strategies."
  },
  gapAnalysis: {
    criticalGaps: ["Express.js experience", "Redux state management"],
    niceToHaveGaps: ["Material-UI", "AWS certification"],
    questions: [
      {
        category: "Backend Development",
        question: "Do you have experience with Express.js framework for Node.js?",
        importance: "critical"
      }
    ]
  }
};

export const testTemplates = {
  modern: {
    id: "modern",
    name: "Modern Professional",
    description: "Clean, modern design suitable for tech roles",
    category: "professional"
  },
  executive: {
    id: "executive",
    name: "Executive Summary",
    description: "Formal template for executive positions",
    category: "executive"
  }
};

// Helper function to create test database fixtures
export async function createTestUser(db: any) {
  const user = {
    id: "test-user-123",
    email: "test@example.com",
    createdAt: new Date(),
    updatedAt: new Date()
  };
  
  return user;
}

// Helper function to create test resume version
export async function createTestResumeVersion(db: any, userId: string) {
  const resumeVersion = {
    id: "test-resume-123",
    userId: userId,
    originalContent: sampleResumeData,
    status: "processed",
    createdAt: new Date(),
    updatedAt: new Date()
  };
  
  return resumeVersion;
}