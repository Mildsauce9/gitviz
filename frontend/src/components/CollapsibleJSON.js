import React, { useState } from 'react';
import './CollapsibleJSON.css';

/**
 * CollapsibleJSON Component
 * Displays JSON data in a collapsible tree structure for easy navigation
 */
const CollapsibleJSON = ({ data, level = 0 }) => {
  if (data === null) {
    return <span className="json-null">null</span>;
  }

  if (data === undefined) {
    return <span className="json-undefined">undefined</span>;
  }

  if (typeof data === 'string') {
    return <span className="json-string">"{data}"</span>;
  }

  if (typeof data === 'number') {
    return <span className="json-number">{data}</span>;
  }

  if (typeof data === 'boolean') {
    return <span className="json-boolean">{data.toString()}</span>;
  }

  if (Array.isArray(data)) {
    return <CollapsibleArray data={data} level={level} />;
  }

  if (typeof data === 'object') {
    return <CollapsibleObject data={data} level={level} />;
  }

  return <span>{String(data)}</span>;
};

const CollapsibleObject = ({ data, level }) => {
  const [isOpen, setIsOpen] = useState(level < 2); // Auto-expand first 2 levels
  const keys = Object.keys(data);

  if (keys.length === 0) {
    return <span className="json-empty">{'{}'}</span>;
  }

  return (
    <div className="json-object" style={{ marginLeft: level > 0 ? '20px' : '0' }}>
      <span className="json-toggle" onClick={() => setIsOpen(!isOpen)}>
        <span className={`arrow ${isOpen ? 'open' : 'closed'}`}>▶</span>
        <span className="json-bracket">{'{'}</span>
        {!isOpen && <span className="json-preview">...{keys.length} keys...</span>}
        {!isOpen && <span className="json-bracket">{'}'}</span>}
      </span>
      
      {isOpen && (
        <div className="json-content">
          {keys.map((key, index) => (
            <div key={key} className="json-property">
              <span className="json-key">"{key}"</span>
              <span className="json-colon">: </span>
              <CollapsibleJSON data={data[key]} level={level + 1} />
              {index < keys.length - 1 && <span className="json-comma">,</span>}
            </div>
          ))}
        </div>
      )}
      
      {isOpen && <span className="json-bracket">{'}'}</span>}
    </div>
  );
};

const CollapsibleArray = ({ data, level }) => {
  const [isOpen, setIsOpen] = useState(level < 2); // Auto-expand first 2 levels

  if (data.length === 0) {
    return <span className="json-empty">[]</span>;
  }

  return (
    <div className="json-array" style={{ marginLeft: level > 0 ? '20px' : '0' }}>
      <span className="json-toggle" onClick={() => setIsOpen(!isOpen)}>
        <span className={`arrow ${isOpen ? 'open' : 'closed'}`}>▶</span>
        <span className="json-bracket">[</span>
        {!isOpen && <span className="json-preview">...{data.length} items...</span>}
        {!isOpen && <span className="json-bracket">]</span>}
      </span>
      
      {isOpen && (
        <div className="json-content">
          {data.map((item, index) => (
            <div key={index} className="json-array-item">
              <CollapsibleJSON data={item} level={level + 1} />
              {index < data.length - 1 && <span className="json-comma">,</span>}
            </div>
          ))}
        </div>
      )}
      
      {isOpen && <span className="json-bracket">]</span>}
    </div>
  );
};

export default CollapsibleJSON;
