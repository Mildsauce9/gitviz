import React, { useState, useEffect, useRef } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { getAnalysisWithDiagram, getAnalysisSummary, getMetadataStatistics } from '../services/api';
import './ResultsPage.css';
import mermaid from 'mermaid';

const ResultsPage = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const mermaidRef = useRef(null);
  const renderCounterRef = useRef(0);
  
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [diagramCode, setDiagramCode] = useState('');
  const [summary, setSummary] = useState(null);
  const [statistics, setStatistics] = useState(null);
  const [activeTab, setActiveTab] = useState('diagram');
  const [zoom, setZoom] = useState(1.8); // default zoom
  const [panX, setPanX] = useState(0); // Will be recalculated after diagram renders
  const [panY, setPanY] = useState(0);
  const [diagramScale, setDiagramScale] = useState(1.5); // Scale for diagram rendering (1.5x = 50% larger)

  useEffect(() => {
    // Initialize Mermaid with larger node and text sizes
    mermaid.initialize({ 
      startOnLoad: false,
      theme: 'default',
      securityLevel: 'loose',
      // Increase diagram element sizes
      flowchart: {
        nodeSpacing: 100,      // Increased from default ~50
        rankSpacing: 150,      // Increased from default ~50
        padding: 20,
        curve: 'linear'
      },
      // Global font size increase
      fontSize: 34,            // Increased to 34px for better readability
      fontFamily: 'arial, sans-serif',
      // SVG and text rendering settings
      securityLevel: 'loose',
      // Make edges thicker
      lineWidth: 3
    });
  }, []);

  // Apply zoom transform to wrapper with proper scaling
  const applyZoomToWrapper = () => {
    if (mermaidRef.current) {
      const wrapper = mermaidRef.current;
      wrapper.style.transform = `scale(${zoom}) translate(${panX}px, ${panY}px)`;
      console.log('[DIAGRAM] Applied zoom:', zoom, 'pan:', panX, panY);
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

  useEffect(() => {
    const fetchData = async () => {
      // Check if we have repository data from navigation
      const { repositoryId, owner, name } = location.state || {};
      
      if (!repositoryId) {
        setError('No repository data found. Please analyze a repository first.');
        setLoading(false);
        return;
      }

      try {
        setLoading(true);
        
        // Fetch diagram, summary, and statistics in parallel
        const [diagramData, summaryData, statsData] = await Promise.all([
          getAnalysisWithDiagram(repositoryId),
          getAnalysisSummary(repositoryId).catch(() => null),
          getMetadataStatistics(repositoryId).catch(() => null)
        ]);

        if (diagramData && diagramData.mermaid_code) {
          setDiagramCode(diagramData.mermaid_code);
          setSummary(summaryData);
          setStatistics(statsData);
        } else {
          setError('No diagram generated yet. The analysis may still be processing.');
        }
      } catch (err) {
        setError(err.message || 'Failed to fetch analysis results.');
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [location.state]);

  // Re-render diagram when activeTab changes to 'diagram' AND diagramCode exists
  useEffect(() => {
    if (activeTab === 'diagram' && diagramCode && mermaidRef.current) {
      console.log('[DIAGRAM] Starting render process');
      
      // Reset diagram scale when rendering a new diagram
      setDiagramScale(1.5);
      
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
              // After render, apply zoom to wrapper and center diagram
              applyZoomToWrapper();
              centerDiagram();
            }).catch((err) => {
              console.error('[DIAGRAM] Mermaid.run() error:', err);
              // Fallback to contentLoaded
              console.log('[DIAGRAM] Trying fallback with contentLoaded');
              mermaid.contentLoaded();
              setTimeout(() => {
                applyZoomToWrapper();
                centerDiagram();
              }, 100);
            });
          } else {
            // Fallback for older versions
            console.log('[DIAGRAM] mermaid.run not available, using contentLoaded');
            mermaid.contentLoaded();
            setTimeout(() => {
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
              applyZoomToWrapper();
              centerDiagram();
            }, 100);
          } catch (e2) {
            console.error('[DIAGRAM] All rendering attempts failed:', e2);
          }
        }
      }, 100);
    }
  }, [activeTab, diagramCode]);

  // Update zoom transform when zoom or pan state changes
  useEffect(() => {
    if (activeTab === 'diagram' && mermaidRef.current) {
      applyZoomToWrapper();
    }
  }, [zoom, panX, panY, activeTab]);

  // Apply scale to mermaid diagram using CSS transform (much simpler)
  useEffect(() => {
    if (activeTab === 'diagram' && mermaidRef.current) {
      const mermaidDiv = mermaidRef.current.querySelector('.mermaid');
      if (mermaidDiv) {
        mermaidDiv.style.transform = `scale(${diagramScale})`;
        mermaidDiv.style.transformOrigin = '0 0';
        mermaidDiv.style.width = `${100 * diagramScale}%`;
        mermaidDiv.style.height = 'auto';
        console.log('[DIAGRAM] Applied diagram scale:', diagramScale);
      }
    }
  }, [diagramScale, activeTab]);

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
          <label style={{ color: '#ccc' }}>Zoom:</label>
          <button onClick={() => setZoom(z => Math.max(0.2, +(z - 0.2).toFixed(2)))}>-</button>
          <input type="range" min="0.2" max="3" step="0.1" value={zoom} onChange={(e) => setZoom(parseFloat(e.target.value))} />
          <button onClick={() => setZoom(z => Math.min(5, +(z + 0.2).toFixed(2)))}>+</button>
          <button onClick={() => { setZoom(1.8); setPanX(0); setPanY(0); centerDiagram(); }}>Reset</button>
        </div>
      )}

      {/* Scale controls for diagram */}
      {activeTab === 'diagram' && (
        <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginBottom: 12 }}>
          <label style={{ color: '#ccc' }}>Diagram Size:</label>
          <button onClick={() => setDiagramScale(s => Math.max(0.5, +(s - 0.1).toFixed(2)))}>-</button>
          <input type="range" min="0.5" max="3.0" step="0.1" value={diagramScale} onChange={(e) => setDiagramScale(parseFloat(e.target.value))} />
          <button onClick={() => setDiagramScale(s => Math.min(3.0, +(s + 0.1).toFixed(2)))}>+</button>
          <button onClick={() => setDiagramScale(1.5)}>Reset</button>
          <span style={{ color: '#aaa', fontSize: '12px' }}>{(diagramScale * 100).toFixed(0)}%</span>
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
          className={`tab ${activeTab === 'summary' ? 'active' : ''}`}
          onClick={() => setActiveTab('summary')}
        >
          Summary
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

        {activeTab === 'summary' && (
          <div className="summary-container">
            {summary ? (
              <pre>{JSON.stringify(summary, null, 2)}</pre>
            ) : (
              <p>No summary available</p>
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