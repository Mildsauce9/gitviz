import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { analyzeRepositoryStream } from '../services/api';
import ProgressBar from '../components/ProgressBar';
import './LandingPage.css';

const LandingPage = () => {
  const [repoUrl, setRepoUrl] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [currentStage, setCurrentStage] = useState(null);
  const [stageContent, setStageContent] = useState('');
  const [progress, setProgress] = useState({ current: 0, total: 0, file: '' });
  const navigate = useNavigate();

  // Map status to stage info
  const getStageInfo = (status) => {
    if (!status) return null;
    
    if (status.includes('parsing') || status === 'url_parsed') {
      return { 
        number: 1, 
        title: 'Parsing Repository Structure',
        type: 'parsing'
      };
    } else if (status.includes('analyzing')) {
      return { 
        number: 2, 
        title: 'Analyzing Architecture with AI',
        type: 'analyzing'
      };
    } else if (status.includes('diagram') || status.includes('generating')) {
      return { 
        number: 3, 
        title: 'Generating Mermaid Diagram',
        type: 'diagram'
      };
    }
    return null;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setStageContent('');
    setCurrentStage(null);
    setProgress({ current: 0, total: 0, file: '' });
    
    if (!repoUrl.trim()) {
      setError('Please enter a GitHub repository URL');
      return;
    }

    setLoading(true);
    let hasNavigated = false;  // Track if we've already navigated
    
    try {
      const result = await analyzeRepositoryStream(repoUrl, [], (data) => {
        console.log('[DEBUG] Stream data received:', data);
        
        // STEP 1: Check if diagram is ready OR cached - navigate immediately
        if ((data.status === 'diagram_ready' || data.status === 'cached') && data.result && !hasNavigated) {
          console.log('[DEBUG] Diagram ready/cached! Navigating to results page...');
          hasNavigated = true;
          setLoading(false);
          
          // Navigate to results page with repository data
          navigate('/results', { 
            state: { 
              repositoryId: data.result.repository_id,
              owner: data.result.owner,
              name: data.result.name,
              trackBComplete: data.status === 'cached' ? true : false  // Cached means everything is done
            } 
          });
          return;  // Don't process further updates on landing page
        }
        
        // STEP 1.5: Check if complete status (fallback)
        if (data.status === 'complete' && data.result && !hasNavigated) {
          console.log('[DEBUG] Analysis complete! Navigating to results page...');
          hasNavigated = true;
          setLoading(false);
          
          navigate('/results', { 
            state: { 
              repositoryId: data.result.repository_id,
              owner: data.result.owner,
              name: data.result.name,
              trackBComplete: true
            } 
          });
          return;
        }
        
        // Skip further processing if we've already navigated
        if (hasNavigated) {
          return;
        }
        
        // STEP 2: Determine the stage FIRST before processing anything else
        let stageInfo = null;
        if (data.status?.includes('parsing')) {
          stageInfo = { number: 1, title: 'Parsing Repository Structure', type: 'parsing' };
        } else if (data.status?.includes('analyzing')) {
          stageInfo = { number: 2, title: 'Analyzing Architecture with AI', type: 'analyzing' };
        } else if (data.status?.includes('diagram') || data.status?.includes('generating') || data.status?.includes('track')) {
          stageInfo = { number: 3, title: 'Generating Diagram & Analysis', type: 'diagram' };
        }
        
        // Update stage if detected and different from current
        if (stageInfo && (!currentStage || currentStage.type !== stageInfo.type)) {
          console.log('[DEBUG] Stage changed to:', stageInfo);
          setCurrentStage(stageInfo);
          setStageContent('');
          // Reset progress when moving to a NEW stage (not same stage)
          if (currentStage && stageInfo.type !== currentStage.type) {
            setProgress({ current: 0, total: 0, file: '' });
          }
        }
        
        // STEP 3: Parse progress information (ONLY for parsing stage)
        if (data.progress && data.status?.includes('parsing')) {
          const current = data.progress.current || 0;
          const total = data.progress.total || 0;
          
          // Extract file name from message
          const fileMatch = data.message?.match(/Parsing\s+([^\s]+)\s+\(/);
          const file = fileMatch ? fileMatch[1] : '';
          
          console.log('[DEBUG] Progress update:', { current, total, file });
          setProgress({ current, total, file });
        }
        
        // STEP 4: Add message to stage content display
        if (data.message) {
          console.log('[DEBUG] Adding message to stage content:', data.message);
          setStageContent(prev => {
            if (prev === '') {
              return data.message;
            }
            return prev + '\n' + data.message;
          });
        }
      });

      // This will only be reached if stream completes without diagram_ready
      // (shouldn't happen in normal flow, but handle gracefully)
      if (result && !hasNavigated) {
        setTimeout(() => {
          navigate('/results', { 
            state: { 
              repositoryId: result.repository_id,
              owner: result.owner,
              name: result.name,
              trackBComplete: true
            } 
          });
        }, 500);
      }
    } catch (err) {
      console.error('[DEBUG] Error:', err);
      setError(err.message || 'Failed to analyze repository. Please try again.');
    } finally {
      if (!hasNavigated) {
        setLoading(false);
      }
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

      {/* Progress stream display - Large rectangular box */}
      {loading && (
        <div className="progress-container">
          {currentStage && (
            <>
              <div className="stage-header">
                <span className="stage-number">Step {currentStage.number}/3</span>
                <h3 className="stage-title">{currentStage.title}</h3>
              </div>
              
              {/* Progress Bar - ONLY show during parsing stage (stage 1) */}
              {currentStage.type === 'parsing' && (
                <div style={{ padding: '0 30px', marginBottom: '20px' }}>
                  {progress.total > 0 ? (
                    <ProgressBar
                      current={progress.current}
                      total={progress.total}
                      label="Parsing Files"
                      currentFile={progress.file}
                      animated={true}
                    />
                  ) : (
                    <div className="progress-initializing" style={{ padding: '20px', textAlign: 'center' }}>
                      <div className="spinner-small"></div>
                      <p>Discovering files...</p>
                    </div>
                  )}
                </div>
              )}
              
              <div className="stage-content">
                {stageContent ? (
                  <div className="content-text">
                    {stageContent.split('\n').map((line, idx) => (
                      <div key={idx} className="content-line">
                        {line}
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="content-line loading-state">
                    <span className="spinner-small"></span>
                    Processing...
                  </div>
                )}
              </div>
            </>
          )}
          {!currentStage && (
            <div className="progress-initializing">
              <div className="spinner-medium"></div>
              <p>Starting analysis...</p>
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