import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { analyzeRepositoryStream } from '../services/api';
import './LandingPage.css';

const LandingPage = () => {
  const [repoUrl, setRepoUrl] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [progress, setProgress] = useState([]);
  const [currentStatus, setCurrentStatus] = useState('');
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setProgress([]);
    setCurrentStatus('');
    
    if (!repoUrl.trim()) {
      setError('Please enter a GitHub repository URL');
      return;
    }

    setLoading(true);
    
    try {
      const result = await analyzeRepositoryStream(repoUrl, [], (data) => {
        // Handle progress updates
        if (data.message) {
          setProgress(prev => [...prev, data.message]);
          setCurrentStatus(data.message);
        }
      });

      if (result) {
        // Navigate to results page with repository data
        navigate('/results', { 
          state: { 
            repositoryId: result.repository_id,
            owner: result.owner,
            name: result.name
          } 
        });
      }
    } catch (err) {
      setError(err.message || 'Failed to analyze repository. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="landing-page">
      <h2>Welcome to GitViz</h2>
      <p>Visualize your Git repositories like never before!</p>
      
      <form onSubmit={handleSubmit} className="repo-input-form">
        <div className="input-group">
          <input
            type="text"
            placeholder="Enter GitHub repository URL (e.g., https://github.com/owner/repo)"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
            disabled={loading}
            className="repo-input"
          />
          <button 
            type="submit" 
            disabled={loading}
            className="analyze-button"
          >
            {loading ? 'Analyzing...' : 'Analyze Repository'}
          </button>
        </div>
        {error && <div className="error-message">{error}</div>}
      </form>

      {/* Progress stream display */}
      {loading && progress.length > 0 && (
        <div className="progress-container">
          <div className="progress-header">
            <div className="spinner-small"></div>
            <h3>Analysis in Progress</h3>
          </div>
          <div className="progress-stream">
            {progress.map((message, index) => (
              <div 
                key={index} 
                className={`progress-item ${index === progress.length - 1 ? 'active' : ''}`}
              >
                {message}
              </div>
            ))}
          </div>
          {currentStatus && (
            <div className="current-status">
              <span className="status-indicator">●</span> {currentStatus}
            </div>
          )}
        </div>
      )}
      
      <div className="example-repos">
        <p className="example-text">Try an example:</p>
        <button 
          onClick={() => setRepoUrl('https://github.com/pallets/flask')}
          className="example-button"
          disabled={loading}
        >
          pallets/flask
        </button>
        <button 
          onClick={() => setRepoUrl('https://github.com/django/django')}
          className="example-button"
          disabled={loading}
        >
          django/django
        </button>
      </div>
    </div>
  );
};

export default LandingPage;