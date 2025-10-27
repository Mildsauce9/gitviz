import React from 'react';
import './ProgressBar.css';

/**
 * ProgressBar Component
 * Displays a horizontal progress bar with percentage and file count
 * 
 * Props:
 *   - current: Current progress (0-100 or current iteration)
 *   - total: Total items (for calculating percentage)
 *   - label: Label to display (e.g., "Parsing files")
 *   - currentFile: Current file being processed (optional)
 *   - animated: Whether to animate the bar (default: true)
 */
const ProgressBar = ({ 
  current = 0, 
  total = 100, 
  label = 'Processing', 
  currentFile = null,
  animated = true 
}) => {
  // Calculate percentage (handle both 0-100 and iteration count)
  const percentage = total > 0 ? Math.min((current / total) * 100, 100) : 0;
  
  return (
    <div className="progress-bar-container">
      <div className="progress-header">
        <span className="progress-label">{label}</span>
        <span className="progress-percentage">{Math.round(percentage)}%</span>
      </div>
      
      <div className="progress-bar-wrapper">
        <div 
          className={`progress-bar-fill ${animated ? 'animated' : ''}`}
          style={{ width: `${percentage}%` }}
        />
      </div>
      
      <div className="progress-footer">
        <span className="progress-counter">
          {current} / {total}
        </span>
        {currentFile && (
          <span className="progress-file" title={currentFile}>
            {currentFile.length > 40 
              ? currentFile.substring(0, 37) + '...' 
              : currentFile
            }
          </span>
        )}
      </div>
    </div>
  );
};

export default ProgressBar;
