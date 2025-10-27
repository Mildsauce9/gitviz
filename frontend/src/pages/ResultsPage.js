import React, { useState, useEffect, useRef } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { getAnalysisWithDiagram, getFinalSummary, getMetadataStatistics } from '../services/api';
import CollapsibleJSON from '../components/CollapsibleJSON';
import './ResultsPage.css';
import mermaid from 'mermaid';

const ResultsPage = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const mermaidRef = useRef(null);
  const renderCounterRef = useRef(0);
  const pollIntervalRef = useRef(null);  // Track polling interval
  
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [diagramCode, setDiagramCode] = useState('');
  const [analysisData, setAnalysisData] = useState(null);  // Changed from summary to analysisData
  const [statistics, setStatistics] = useState(null);
  const [activeTab, setActiveTab] = useState('diagram');
  const [zoom, setZoom] = useState(1.0); // Start at 100% zoom
  const [panX, setPanX] = useState(0);
  const [panY, setPanY] = useState(0);
  const [diagramScale, setDiagramScale] = useState(1.0); // Normal default scale (100%)
  const [trackBComplete, setTrackBComplete] = useState(false);  // Track B completion status
  const [trackBLoading, setTrackBLoading] = useState(false);  // Track B loading status

  useEffect(() => {
    // Initialize Mermaid with normal default settings - no max width constraints
    mermaid.initialize({ 
      startOnLoad: false,
      theme: 'default',
      securityLevel: 'loose',
      flowchart: {
        useMaxWidth: false,  // Don't constrain width
        htmlLabels: true,
        curve: 'basis'
      }
    });
  }, []);

  // Apply zoom transform to wrapper with proper scaling
  const applyZoomToWrapper = () => {
    if (mermaidRef.current) {
      const wrapper = mermaidRef.current;
      // Apply transform directly without translate (pan is handled by scroll)
      wrapper.style.transform = `scale(${zoom})`;
      wrapper.style.transformOrigin = 'top left';
      console.log('[DIAGRAM] Applied zoom:', zoom);
    }
  };

  // Center the diagram by adjusting scroll position
  const centerDiagram = () => {
    setTimeout(() => {
      const container = document.querySelector('.diagram-container');
      if (container) {
        // Center horizontally and vertically
        const scrollLeft = (container.scrollWidth - container.clientWidth) / 2;
        const scrollTop = (container.scrollHeight - container.clientHeight) / 2;
        container.scrollLeft = Math.max(0, scrollLeft);
        container.scrollTop = Math.max(0, scrollTop);
        console.log('[DIAGRAM] Centered diagram - scrollLeft:', scrollLeft, 'scrollTop:', scrollTop);
      }
    }, 150);
  };

  // Poll for Track B updates
  const pollTrackB = async (repositoryId) => {
    try {
      console.log('[ResultsPage] Polling for Track B updates...');
      const analysisResponse = await getFinalSummary(repositoryId);
      
      if (analysisResponse && analysisResponse.status === 'complete') {
        console.log('[ResultsPage] Track B complete!');
        setAnalysisData(analysisResponse);
        setTrackBComplete(true);
        setTrackBLoading(false);
        
        // Stop polling
        if (pollIntervalRef.current) {
          clearInterval(pollIntervalRef.current);
          pollIntervalRef.current = null;
        }
      } else {
        console.log('[ResultsPage] Track B still processing...');
      }
    } catch (err) {
      console.error('[ResultsPage] Error polling Track B:', err);
    }
  };

  useEffect(() => {
    const fetchData = async () => {
      // Check if we have repository data from navigation
      const { repositoryId, owner, name, trackBComplete: initialTrackBComplete } = location.state || {};
      
      if (!repositoryId) {
        setError('No repository data found. Please analyze a repository first.');
        setLoading(false);
        return;
      }

      try {
        setLoading(true);
        
        // Fetch diagram and statistics immediately
        const [diagramData, statsData] = await Promise.all([
          getAnalysisWithDiagram(repositoryId),
          getMetadataStatistics(repositoryId).catch(() => null)
        ]);

        if (diagramData && diagramData.mermaid_code) {
          setDiagramCode(diagramData.mermaid_code);
          setStatistics(statsData);
        } else {
          setError('No diagram generated yet. The analysis may still be processing.');
          setLoading(false);
          return;
        }
        
        // Check Track B status
        const analysisResponse = await getFinalSummary(repositoryId).catch(() => null);
        
        if (analysisResponse && analysisResponse.status === 'complete') {
          console.log('[ResultsPage] Track B already complete');
          setAnalysisData(analysisResponse);
          setTrackBComplete(true);
        } else if (initialTrackBComplete === false) {
          // Track B is still running - start polling
          console.log('[ResultsPage] Track B still running, starting polling...');
          setTrackBLoading(true);
          setTrackBComplete(false);
          
          // Poll every 3 seconds
          pollIntervalRef.current = setInterval(() => {
            pollTrackB(repositoryId);
          }, 3000);
          
          // Also poll immediately
          pollTrackB(repositoryId);
        }
        
      } catch (err) {
        setError(err.message || 'Failed to fetch analysis results.');
      } finally {
        setLoading(false);
      }
    };

    fetchData();
    
    // Cleanup polling on unmount
    return () => {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
        pollIntervalRef.current = null;
      }
    };
  }, [location.state]);

  // Re-render diagram when activeTab changes to 'diagram' AND diagramCode exists
  useEffect(() => {
    if (activeTab === 'diagram' && diagramCode && mermaidRef.current) {
      console.log('[DIAGRAM] Starting render process for tab switch');
      
      // Clear previous content
      mermaidRef.current.innerHTML = '';
      
      // Generate a unique ID for this diagram instance
      renderCounterRef.current++;
      const diagramId = `mermaid-${renderCounterRef.current}`;
      
      // Create the diagram div
      const diagramDiv = document.createElement('div');
      diagramDiv.id = diagramId;
      diagramDiv.className = 'mermaid';
      diagramDiv.innerHTML = diagramCode;
      
      // Append to the ref
      mermaidRef.current.appendChild(diagramDiv);
      
      console.log('[DIAGRAM] Created element with id:', diagramId);
      console.log('[DIAGRAM] Diagram code length:', diagramCode.length);
      
      // Use mermaid.run() to render all mermaid divs after DOM is updated
      setTimeout(() => {
        try {
          console.log('[DIAGRAM] Calling mermaid.run()');
          
          // Check if mermaid.run exists (v10+ API)
          if (mermaid.run && typeof mermaid.run === 'function') {
            mermaid.run().then(() => {
              console.log('[DIAGRAM] Mermaid.run() completed successfully');
              // After render, apply scale to the diagram elements
              const mermaidDiv = mermaidRef.current.querySelector('.mermaid');
              if (mermaidDiv) {
                mermaidDiv.style.transform = `scale(${diagramScale})`;
                mermaidDiv.style.transformOrigin = '0 0';
                mermaidDiv.style.width = `${100 / diagramScale}%`;
                mermaidDiv.style.height = 'auto';
                console.log('[DIAGRAM] Applied diagram scale after render:', diagramScale);
              }
              // Apply zoom to wrapper and center diagram
              applyZoomToWrapper();
              centerDiagram();
            }).catch((err) => {
              console.error('[DIAGRAM] Mermaid.run() error:', err);
              // Fallback to contentLoaded
              console.log('[DIAGRAM] Trying fallback with contentLoaded');
              mermaid.contentLoaded();
              setTimeout(() => {
                const mermaidDiv = mermaidRef.current.querySelector('.mermaid');
                if (mermaidDiv) {
                  mermaidDiv.style.transform = `scale(${diagramScale})`;
                  mermaidDiv.style.transformOrigin = '0 0';
                  mermaidDiv.style.width = `${100 / diagramScale}%`;
                  mermaidDiv.style.height = 'auto';
                }
                applyZoomToWrapper();
                centerDiagram();
              }, 100);
            });
          } else {
            // Fallback for older versions
            console.log('[DIAGRAM] mermaid.run not available, using contentLoaded');
            mermaid.contentLoaded();
            setTimeout(() => {
              const mermaidDiv = mermaidRef.current.querySelector('.mermaid');
              if (mermaidDiv) {
                mermaidDiv.style.transform = `scale(${diagramScale})`;
                mermaidDiv.style.transformOrigin = '0 0';
                mermaidDiv.style.width = `${100 / diagramScale}%`;
                mermaidDiv.style.height = 'auto';
              }
              applyZoomToWrapper();
              centerDiagram();
            }, 100);
          }
        } catch (e) {
          console.error('[DIAGRAM] Error:', e);
          // Final fallback
          try {
            mermaid.contentLoaded();
            setTimeout(() => {
              const mermaidDiv = mermaidRef.current.querySelector('.mermaid');
              if (mermaidDiv) {
                mermaidDiv.style.transform = `scale(${diagramScale})`;
                mermaidDiv.style.transformOrigin = '0 0';
                mermaidDiv.style.width = `${100 / diagramScale}%`;
                mermaidDiv.style.height = 'auto';
              }
              applyZoomToWrapper();
              centerDiagram();
            }, 100);
          } catch (e2) {
            console.error('[DIAGRAM] All rendering attempts failed:', e2);
          }
        }
      }, 100);
    }
  }, [activeTab, diagramCode]); // Remove diagramScale from dependencies to avoid re-render on scale change

  // Separate effect for diagram scale changes (don't trigger full re-render)
  useEffect(() => {
    if (activeTab === 'diagram' && mermaidRef.current) {
      const mermaidDiv = mermaidRef.current.querySelector('.mermaid');
      if (mermaidDiv) {
        mermaidDiv.style.transform = `scale(${diagramScale})`;
        mermaidDiv.style.transformOrigin = '0 0';
        mermaidDiv.style.width = `${100 / diagramScale}%`;
        mermaidDiv.style.height = 'auto';
        console.log('[DIAGRAM] Updated diagram scale:', diagramScale);
      }
    }
  }, [diagramScale, activeTab]);

  // Update zoom transform when zoom state changes
  useEffect(() => {
    if (activeTab === 'diagram' && mermaidRef.current) {
      applyZoomToWrapper();
    }
  }, [zoom, activeTab]);

  if (loading) {
    return (
      <div className="results-page">
        <div className="loading-container">
          <div className="spinner"></div>
          <p>Loading analysis results...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="results-page">
        <div className="error-container">
          <h2>Error</h2>
          <p className="error-message">{error}</p>
          <button onClick={() => navigate('/')} className="back-button">
            Back to Home
          </button>
        </div>
      </div>
    );
  }

  const { owner, name } = location.state || {};

  return (
    <div className="results-page">
      <div className="results-header">
        <h2>Analysis Results: {owner}/{name}</h2>
        <button onClick={() => navigate('/')} className="back-button">
          Analyze Another Repository
        </button>
      </div>

      {/* Zoom controls */}
      {activeTab === 'diagram' && (
        <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginBottom: 12 }}>
          <label style={{ color: '#ccc', fontWeight: 'bold' }}>Zoom:</label>
          <button onClick={() => setZoom(z => Math.max(0.3, +(z - 0.1).toFixed(2)))} style={{ padding: '5px 15px', fontSize: '16px' }}>-</button>
          <input type="range" min="0.3" max="2.5" step="0.1" value={zoom} onChange={(e) => setZoom(parseFloat(e.target.value))} style={{ width: '200px' }} />
          <button onClick={() => setZoom(z => Math.min(2.5, +(z + 0.1).toFixed(2)))} style={{ padding: '5px 15px', fontSize: '16px' }}>+</button>
          <span style={{ color: '#aaa', fontSize: '14px', minWidth: '50px' }}>{(zoom * 100).toFixed(0)}%</span>
          <button onClick={() => { setZoom(1.0); centerDiagram(); }} style={{ padding: '5px 15px' }}>Reset Zoom</button>
        </div>
      )}

      {/* Scale controls for diagram */}
      {activeTab === 'diagram' && (
        <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginBottom: 12 }}>
          <label style={{ color: '#ccc', fontWeight: 'bold' }}>Diagram Size:</label>
          <button onClick={() => setDiagramScale(s => Math.max(0.5, +(s - 0.1).toFixed(2)))} style={{ padding: '5px 15px', fontSize: '16px' }}>-</button>
          <input type="range" min="0.5" max="3.0" step="0.1" value={diagramScale} onChange={(e) => setDiagramScale(parseFloat(e.target.value))} style={{ width: '200px' }} />
          <button onClick={() => setDiagramScale(s => Math.min(3.0, +(s + 0.1).toFixed(2)))} style={{ padding: '5px 15px', fontSize: '16px' }}>+</button>
          <span style={{ color: '#aaa', fontSize: '14px', minWidth: '50px' }}>{(diagramScale * 100).toFixed(0)}%</span>
          <button onClick={() => setDiagramScale(1.0)} style={{ padding: '5px 15px' }}>Reset Size</button>
        </div>
      )}

      <div className="tabs">
        <button 
          className={`tab ${activeTab === 'diagram' ? 'active' : ''}`}
          onClick={() => setActiveTab('diagram')}
        >
          Diagram
        </button>
        <button 
          className={`tab ${activeTab === 'analysis' ? 'active' : ''}`}
          onClick={() => setActiveTab('analysis')}
        >
          Analysis
        </button>
        <button 
          className={`tab ${activeTab === 'statistics' ? 'active' : ''}`}
          onClick={() => setActiveTab('statistics')}
        >
          Statistics
        </button>
      </div>

      <div className="tab-content">
        {activeTab === 'diagram' && (
          <div className="diagram-container">
            {diagramCode ? (
              <div ref={mermaidRef} className="mermaid-wrapper">
                {/* Mermaid diagram will be rendered here by useEffect */}
              </div>
            ) : (
              <p>No diagram available</p>
            )}
          </div>
        )}

        {activeTab === 'analysis' && (
          <div className="analysis-container">
            {trackBLoading ? (
              <div className="loading-container">
                <div className="spinner"></div>
                <p>Summarizing with AI...</p>
                <p style={{ fontSize: '14px', color: '#aaa', marginTop: '10px' }}>
                  Track B analysis is running in the background. This may take a few moments.
                </p>
              </div>
            ) : analysisData ? (
              <div className="analysis-content">
                <h3>Track B Analysis Results</h3>
                <CollapsibleJSON data={analysisData} />
              </div>
            ) : (
              <p>No analysis available. Track B may not have been executed yet.</p>
            )}
          </div>
        )}

        {activeTab === 'statistics' && (
          <div className="statistics-container">
            {statistics ? (
              <div className="stats-grid">
                <div className="stat-card">
                  <h3>Total Files</h3>
                  <p className="stat-value">{statistics.total_files || 0}</p>
                </div>
                <div className="stat-card">
                  <h3>Total Functions</h3>
                  <p className="stat-value">{statistics.total_functions || 0}</p>
                </div>
                <div className="stat-card">
                  <h3>Total Classes</h3>
                  <p className="stat-value">{statistics.total_classes || 0}</p>
                </div>
                <div className="stat-card">
                  <h3>Total Imports</h3>
                  <p className="stat-value">{statistics.total_imports || 0}</p>
                </div>
              </div>
            ) : (
              <p>No statistics available</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default ResultsPage;