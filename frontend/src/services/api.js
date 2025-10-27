import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

/**
 * Parse GitHub URL to extract owner and repo name
 */
export const parseGitHubUrl = (url) => {
  try {
    // Handle both full URLs and owner/repo format
    const patterns = [
      /github\.com\/([^\/]+)\/([^\/]+)/,  // https://github.com/owner/repo
      /^([^\/]+)\/([^\/]+)$/,              // owner/repo
    ];

    for (const pattern of patterns) {
      const match = url.match(pattern);
      if (match) {
        return {
          owner: match[1],
          name: match[2].replace('.git', ''),
        };
      }
    }
    
    throw new Error('Invalid GitHub URL format');
  } catch (error) {
    throw new Error('Please enter a valid GitHub repository URL');
  }
};

/**
 * Analyze a GitHub repository with streaming updates
 */
export const analyzeRepositoryStream = async (githubUrl, entryPoints = [], onProgress) => {
  try {
    const { owner, name } = parseGitHubUrl(githubUrl);
    
    const response = await fetch(`${API_BASE_URL}/api/repositories/analyze/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        owner,
        name,
        github_url: githubUrl,
        entry_points: entryPoints.length > 0 ? entryPoints : ['main.py', 'app.py', 'index.py', 'index.js']
      })
    });

    if (!response.ok) {
      throw new Error('Failed to start analysis');
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();

    let result = null;
    let buffer = ''; // Buffer for incomplete SSE messages

    while (true) {
      const { done, value } = await reader.read();
      
      if (done) break;

      // Accumulate chunks in buffer
      buffer += decoder.decode(value, { stream: true });
      
      // Process complete lines
      const lines = buffer.split('\n');
      buffer = lines.pop() || ''; // Keep incomplete line in buffer

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const jsonStr = line.substring(6).trim();
            if (jsonStr) {
              const data = JSON.parse(jsonStr);
              
              // Call progress callback
              if (onProgress) {
                onProgress(data);
              }

              // Check if complete
              if (data.status === 'complete' && data.result) {
                result = data.result;
              }

              // Check for error
              if (data.error) {
                throw new Error(data.error);
              }
            }
          } catch (parseError) {
            console.warn('Failed to parse SSE line:', line, parseError);
            // Continue to next line
          }
        }
      }
    }

    return result;
  } catch (error) {
    if (error.response) {
      throw new Error(error.response.data.detail || 'Failed to analyze repository');
    }
    throw error;
  }
};

/**
 * Analyze a GitHub repository
 */
export const analyzeRepository = async (githubUrl, entryPoints = []) => {
  try {
    const { owner, name } = parseGitHubUrl(githubUrl);
    
    const response = await api.post('/api/repositories/analyze', {
      owner,
      name,
      github_url: githubUrl,
      entry_points: entryPoints.length > 0 ? entryPoints : ['main.py', 'app.py', 'index.py', 'index.js']
    });
    
    return response.data;
  } catch (error) {
    if (error.response) {
      throw new Error(error.response.data.detail || 'Failed to analyze repository');
    }
    throw error;
  }
};

/**
 * Get repository analysis status
 */
export const getRepositoryStatus = async (owner, name) => {
  try {
    const response = await api.get(`/api/repositories/${owner}/${name}`);
    return response.data;
  } catch (error) {
    if (error.response?.status === 404) {
      return null;
    }
    throw error;
  }
};

/**
 * Get analysis with diagram
 */
export const getAnalysisWithDiagram = async (repositoryId) => {
  try {
    const response = await api.get(`/api/analysis/repository/${repositoryId}/diagram`);
    return response.data;
  } catch (error) {
    if (error.response) {
      throw new Error(error.response.data.detail || 'Failed to fetch diagram');
    }
    throw error;
  }
};

/**
 * Get analysis summary
 */
export const getAnalysisSummary = async (repositoryId) => {
  try {
    const response = await api.get(`/api/analysis/repository/${repositoryId}/summary`);
    return response.data;
  } catch (error) {
    if (error.response) {
      throw new Error(error.response.data.detail || 'Failed to fetch analysis summary');
    }
    throw error;
  }
};

/**
 * Get parsed metadata statistics
 */
export const getMetadataStatistics = async (repositoryId) => {
  try {
    const response = await api.get(`/api/parsed_metadata/repository/${repositoryId}/statistics`);
    return response.data;
  } catch (error) {
    if (error.response) {
      throw new Error(error.response.data.detail || 'Failed to fetch statistics');
    }
    throw error;
  }
};

/**
 * Check API health
 */
export const checkHealth = async () => {
  try {
    const response = await api.get('/api/health');
    return response.data;
  } catch (error) {
    throw new Error('Backend API is not responding');
  }
};

export default api;
