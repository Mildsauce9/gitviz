import React, { useState, useEffect, useRef } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { getAnalysisWithDiagram, getAnalysisSummary, getMetadataStatistics } from '../services/api';
import './ResultsPage.css';
import mermaid from 'mermaid';

const ResultsPage = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const mermaidRef = useRef(null);
  
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [diagramCode, setDiagramCode] = useState('');
  const [summary, setSummary] = useState(null);
  const [statistics, setStatistics] = useState(null);
  const [activeTab, setActiveTab] = useState('diagram');

  useEffect(() => {
    // Initialize Mermaid
    mermaid.initialize({ 
      startOnLoad: true,
      theme: 'default',
      securityLevel: 'loose',
    });
  }, []);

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

  useEffect(() => {
    // Render Mermaid diagram when code changes
    if (diagramCode && mermaidRef.current) {
      try {
        mermaidRef.current.innerHTML = diagramCode;
        mermaid.contentLoaded();
      } catch (err) {
        console.error('Error rendering Mermaid diagram:', err);
        setError('Failed to render diagram');
      }
    }
  }, [diagramCode]);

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
              <div className="mermaid" ref={mermaidRef}>
                {diagramCode}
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