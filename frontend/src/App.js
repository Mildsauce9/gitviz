import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import Navbar from './components/Navbar';
import Footer from './components/Footer';
import LandingPage from './pages/LandingPage';
import ResultsPage from './pages/ResultsPage';
import TestStreamPage from './pages/TestStreamPage';
import './styles/App.css';

function App() {
  return (
    <Router>
      <div className="app">
        <Navbar />
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/results" element={<ResultsPage />} />
          <Route path="/test-stream" element={<TestStreamPage />} />
        </Routes>
        <Footer />
      </div>
    </Router>
  );
}

export default App;
