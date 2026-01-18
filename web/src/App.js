import React from 'react';
import './App.css';

function App() {
  return (
    <div className="App">
      <header className="App-header">
        <h1>Welcome to Your React App</h1>
        <p>Ready for AWS deployment</p>
        <div className="info-section">
          <h2>Getting Started</h2>
          <ul>
            <li>Run <code>npm install</code> to install dependencies</li>
            <li>Run <code>npm start</code> to start development server</li>
            <li>Run <code>npm run build</code> to create production build</li>
          </ul>
        </div>
      </header>
    </div>
  );
}

export default App;
