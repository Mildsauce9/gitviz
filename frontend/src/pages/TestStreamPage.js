import React, { useState } from 'react';
import ProgressBar from '../components/ProgressBar';
import './LandingPage.css';

/**
 * Test page for debugging streaming functionality
 * Uses the /test/stream endpoint to simulate analysis without full repo scan
 */
const TestStreamPage = () => {
  const [loading, setLoading] = useState(false);
  const [currentStage, setCurrentStage] = useState(null);
  const [stageContent, setStageContent] = useState('');
  const [progress, setProgress] = useState({ current: 0, total: 0, file: '' });
  const [logs, setLogs] = useState([]);

  const addLog = (message) => {
    setLogs(prev => [...prev, `[${new Date().toLocaleTimeString()}] ${message}`]);
  };

  const handleTest = async () => {
    setLoading(true);
    setCurrentStage(null);
    setStageContent('');
    setProgress({ current: 0, total: 0, file: '' });
    setLogs([]);
    
    addLog('Starting test stream...');
    
    try {
      const response = await fetch('http://localhost:8000/test/stream');
      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const text = decoder.decode(value);
        const lines = text.split('\n');

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const jsonData = line.slice(6);
            try {
              const data = JSON.parse(jsonData);
              addLog(`Received: ${JSON.stringify(data)}`);
              
              // Determine stage
              let stageInfo = null;
              if (data.status?.includes('parsing')) {
                stageInfo = { number: 1, title: 'Parsing Repository Structure', type: 'parsing' };
              } else if (data.status?.includes('analyzing')) {
                stageInfo = { number: 2, title: 'Analyzing Architecture with AI', type: 'analyzing' };
              } else if (data.status?.includes('diagram') || data.status?.includes('generating')) {
                stageInfo = { number: 3, title: 'Generating Mermaid Diagram', type: 'diagram' };
              }
              
              // Update stage
              if (stageInfo && (!currentStage || currentStage.type !== stageInfo.type)) {
                addLog(`Stage changed to: ${stageInfo.title}`);
                setCurrentStage(stageInfo);
                setStageContent('');
                if (currentStage && stageInfo.type !== currentStage.type) {
                  setProgress({ current: 0, total: 0, file: '' });
                }
              }
              
              // Update progress (only during parsing)
              if (data.progress && data.status?.includes('parsing')) {
                const current = data.progress.current || 0;
                const total = data.progress.total || 0;
                const fileMatch = data.message?.match(/Parsing\s+([^\s]+)\s+\(/);
                const file = fileMatch ? fileMatch[1] : '';
                
                addLog(`Progress: ${current}/${total} - ${file}`);
                setProgress({ current, total, file });
              }
              
              // Add message to stage content
              if (data.message) {
                setStageContent(prev => prev === '' ? data.message : prev + '\n' + data.message);
              }
              
              // Check if complete
              if (data.status === 'complete') {
                addLog('✅ Stream complete!');
                setTimeout(() => setLoading(false), 500);
              }
            } catch (e) {
              addLog(`Parse error: ${e.message}`);
            }
          }
        }
      }
    } catch (error) {
      addLog(`❌ Error: ${error.message}`);
      setLoading(false);
    }
  };

  return (
    <div className="landing-page">
      <h2>Stream Test Page</h2>
      <p>Test the streaming functionality without analyzing a full repository</p>
      
      <button 
        onClick={handleTest}
        disabled={loading}
        className="analyze-button"
        style={{ marginBottom: '20px' }}
      >
        {loading ? 'Testing Stream...' : 'Start Test Stream'}
      </button>

      {/* Progress Display */}
      {loading && currentStage && (
        <div className="progress-container">
          <div className="stage-header">
            <span className="stage-number">Step {currentStage.number}/3</span>
            <h3 className="stage-title">{currentStage.title}</h3>
          </div>
          
          {/* Progress Bar - ONLY during parsing */}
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
        </div>
      )}

      {/* Debug Logs */}
      <div style={{ marginTop: '30px', padding: '20px', background: '#f5f5f5', borderRadius: '8px' }}>
        <h3>Debug Logs</h3>
        <div style={{ 
          maxHeight: '400px', 
          overflow: 'auto', 
          fontFamily: 'monospace', 
          fontSize: '12px',
          background: '#fff',
          padding: '10px',
          borderRadius: '4px'
        }}>
          {logs.map((log, idx) => (
            <div key={idx} style={{ marginBottom: '4px' }}>
              {log}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default TestStreamPage;
