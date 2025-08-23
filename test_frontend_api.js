const axios = require('axios');

async function testTemplateAPI() {
  try {
    console.log('Testing frontend API call...');
    const api = axios.create({
      baseURL: 'http://localhost:8000/api/v1',
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    const response = await api.get('/templates');
    console.log('Full response data:', JSON.stringify(response.data, null, 2));
    console.log('Templates array:', JSON.stringify(response.data.templates, null, 2));
    console.log('Number of templates:', response.data.templates?.length || 0);
    
  } catch (error) {
    console.error('Error:', error.message);
    console.error('Status:', error.response?.status);
    console.error('Response data:', error.response?.data);
  }
}

testTemplateAPI();