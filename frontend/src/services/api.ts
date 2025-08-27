import axios, { AxiosInstance, AxiosResponse } from 'axios';

export interface APIError {
  message: string;
  status: number;
  details?: any;
}

class APIService {
  private api: AxiosInstance;

  constructor() {
    this.api = axios.create({
      baseURL: process.env.REACT_APP_API_BASE_URL || 'http://localhost:8000/api/v1',
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    this.setupInterceptors();
  }

  private setupInterceptors() {
    // Request interceptor
    this.api.interceptors.request.use(
      (config) => {
        return config;
      },
      (error) => {
        return Promise.reject(error);
      }
    );

    // Response interceptor
    this.api.interceptors.response.use(
      (response: AxiosResponse) => {
        return response;
      },
      (error) => {
        const apiError: APIError = {
          message: error.response?.data?.message || error.message || 'An error occurred',
          status: error.response?.status || 500,
          details: error.response?.data,
        };
        return Promise.reject(apiError);
      }
    );
  }

  // Resume parsing endpoints
  async uploadResume(file: File): Promise<any> {
    const formData = new FormData();
    formData.append('file', file);
    
    const response = await this.api.post('/resume/parse', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  }

  // Workflow orchestration endpoints
  async initiateWorkflow(payload: {
    resume_data: any;
    job_description: string;
    template_id?: string;
    preferences?: any;
  }): Promise<any> {
    const response = await this.api.post('/workflow/initiate', payload);
    return response.data;
  }

  async getWorkflowStatus(sessionId: string): Promise<any> {
    const response = await this.api.get(`/workflow/status/${sessionId}`);
    return response.data;
  }

  async updateWorkflowStep(sessionId: string, stepData: any): Promise<any> {
    const response = await this.api.post(`/workflow/update/${sessionId}`, stepData);
    return response.data;
  }

  // Template system endpoints
  async getTemplates(): Promise<any[]> {
    console.log('API: Making request to /templates');
    try {
      const response = await this.api.get('/templates');
      console.log('API: Response received:', response.status);
      console.log('API: Response data:', response.data);
      console.log('API: Templates array:', response.data.templates);
      console.log('API: Templates count:', response.data.templates?.length);
      return response.data.templates;
    } catch (error) {
      console.error('API: Error in getTemplates:', error);
      throw error;
    }
  }

  async getTemplate(templateId: string): Promise<any> {
    const response = await this.api.get(`/templates/${templateId}`);
    return response.data;
  }

  async getTemplatePreview(templateId: string): Promise<string> {
    const response = await this.api.get(`/templates/${templateId}/preview`);
    return response.data;
  }

  // Gap identifier and questionnaire endpoints
  async identifyGaps(payload: {
    resume_data: any;
    job_description: string;
    session_id?: string;
  }): Promise<any> {
    try {
      console.log('API Service: Making request to /questionnaire/analyze-gaps');
      console.log('API Service: Base URL:', this.api.defaults.baseURL);
      console.log('API Service: Payload size:', JSON.stringify(payload).length, 'chars');
      
      const response = await this.api.post('/questionnaire/analyze-gaps', payload);
      console.log('API Service: Response status:', response.status);
      return response.data;
    } catch (error: any) {
      console.error('API Service: identifyGaps failed');
      console.error('API Service: Error details:', {
        message: error.message,
        status: error.response?.status,
        statusText: error.response?.statusText,
        url: error.config?.url,
        baseURL: error.config?.baseURL,
        method: error.config?.method,
        headers: error.config?.headers
      });
      throw error;
    }
  }

  async getQuestionnaire(sessionId: string): Promise<any> {
    const response = await this.api.get(`/questionnaire/${sessionId}`);
    return response.data;
  }

  async submitQuestionnaireResponse(sessionId: string, responseData: any): Promise<any> {
    // Backend expects session_id in request body as well as URL path
    const payload = {
      ...responseData,
      session_id: sessionId
    };
    const response = await this.api.post(`/questionnaire/${sessionId}/submit`, payload);
    return response.data;
  }

  // Cost tracking endpoints
  async getCostSummary(sessionId: string): Promise<any> {
    const response = await this.api.get(`/cost-tracking/summary/${sessionId}`);
    return response.data;
  }

  async getCostBreakdown(sessionId: string): Promise<any> {
    const response = await this.api.get(`/cost-tracking/breakdown/${sessionId}`);
    return response.data;
  }

  // Document generation endpoints
  async generateDocuments(sessionId: string, options: {
    format?: 'pdf' | 'docx' | 'both';
    document_type?: 'resume' | 'cover_letter' | 'both';
    template_id?: string;
    include_qa_validation?: boolean;
  } = {}): Promise<any> {
    const payload = {
      session_id: sessionId,
      format: options.format || 'both',
      document_type: options.document_type || 'both',
      template_id: options.template_id,
      include_qa_validation: options.include_qa_validation !== false
    };
    const response = await this.api.post(`/documents/generate/${sessionId}`, payload);
    return response.data;
  }

  async getGenerationStatus(generationId: string): Promise<any> {
    const response = await this.api.get(`/documents/status/${generationId}`);
    return response.data;
  }

  async listSessionDocuments(sessionId: string): Promise<any> {
    const response = await this.api.get(`/documents/list/${sessionId}`);
    return response.data;
  }

  async downloadDocument(documentId: string): Promise<Blob> {
    const response = await this.api.get(`/documents/download/${documentId}`, {
      responseType: 'blob',
    });
    return response.data;
  }

  // Generic methods
  async get<T = any>(endpoint: string): Promise<T> {
    const response = await this.api.get(endpoint);
    return response.data;
  }

  async post<T = any>(endpoint: string, data?: any): Promise<T> {
    const response = await this.api.post(endpoint, data);
    return response.data;
  }

  async put<T = any>(endpoint: string, data?: any): Promise<T> {
    const response = await this.api.put(endpoint, data);
    return response.data;
  }

  async delete<T = any>(endpoint: string): Promise<T> {
    const response = await this.api.delete(endpoint);
    return response.data;
  }
}

export default new APIService();