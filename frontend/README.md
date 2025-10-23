# GitViz Frontend

React-based frontend for visualizing GitHub repository architectures with Mermaid diagrams.

## Features

- 🔍 Search any GitHub repository by URL
- 🎨 Beautiful, responsive UI with gradient design
- 📊 Interactive Mermaid diagram rendering
- ⚡ Quick access to popular repositories (FastAPI, Streamlit, Flask, etc.)
- 📈 Repository statistics display
- 🔄 Real-time analysis status updates

## Prerequisites

- Node.js 16+ and npm
- Backend API running on `http://localhost:8000`

## Installation

```bash
# Install dependencies
npm install
```

## Running the Application

```bash
# Start development server
npm start
```

The application will open at `http://localhost:3000`.

## Project Structure

```
frontend/
├── public/
│   └── index.html          # HTML template
├── src/
│   ├── components/
│   │   ├── Navbar.js       # Navigation bar
│   │   ├── Footer.js       # Footer component
│   │   └── MermaidDiagram.js  # Mermaid renderer
│   ├── pages/
│   │   ├── LandingPage.js  # Main landing page
│   │   └── ResultsPage.js  # Results with diagram
│   ├── services/
│   │   └── api.js          # Backend API integration
│   ├── styles/
│   │   └── App.css         # All styles
│   ├── App.js              # Main app component
│   └── index.js            # Entry point
├── package.json
└── README.md
```

## Usage

### Searching a Repository

1. Enter a GitHub repository URL in the search box
   - Format: `https://github.com/username/repo`
2. Click the "Diagram" button
3. Wait for the analysis to complete
4. View the generated Mermaid architecture diagram

### Using Example Repositories

Click any of the example repository buttons:
- **FastAPI** - Modern Python web framework
- **Streamlit** - Data app framework
- **Flask** - Lightweight web framework
- **api-analytics** - API analytics library
- **Monkeytype** - Python type inference

The URL will auto-fill and analysis will start automatically.

## API Integration

The frontend communicates with the FastAPI backend through these endpoints:

- `POST /api/repositories/analyze` - Trigger analysis
- `GET /api/repositories/{repo_id}` - Get repository details
- `GET /api/analysis/{analysis_id}` - Get analysis with diagram
- `GET /api/parsed-metadata/{metadata_id}/statistics` - Get code statistics
- `GET /api/health` - Health check

See `src/services/api.js` for implementation details.

## Configuration

### Backend API URL

The frontend proxies requests to the backend. Update `proxy` in `package.json` if your backend runs on a different port:

```json
{
  "proxy": "http://localhost:8000"
}
```

### Environment Variables

Create `.env` file if you need to override defaults:

```bash
REACT_APP_API_URL=http://localhost:8000
```

## Building for Production

```bash
# Create optimized production build
npm run build
```

The build artifacts will be in the `build/` directory.

## Styling

All styles are in `src/styles/App.css`:
- Gradient purple background
- Glassmorphism effects
- Responsive design (mobile-friendly)
- Smooth animations and transitions
- Accessible color contrasts

## Components

### Navbar
- Displays app name "GitViz"
- Links back to home page
- Sticky positioning

### Landing Page
- Title (60px font size)
- Description
- Search box with GitHub URL input
- "Diagram" button
- Example repository buttons
- Loading states during analysis

### Results Page
- Repository name display
- Code statistics panel (files, classes, functions, imports)
- Mermaid diagram rendering
- Back button to home

### Footer
- "Made by Kailash Ramakrishnan"
- Centered text
- Sticky bottom positioning

### Mermaid Diagram
- Renders Mermaid syntax
- Auto-scales for different screen sizes
- Handles rendering errors gracefully

## Troubleshooting

### Backend Connection Issues

Ensure the backend is running:
```bash
cd ..
uvicorn api.main:app --reload
```

### npm install fails

Try clearing cache:
```bash
npm cache clean --force
rm -rf node_modules package-lock.json
npm install
```

### Mermaid diagram not rendering

- Check browser console for errors
- Verify the backend is returning valid Mermaid syntax
- Try refreshing the page

## Development

### Adding New Features

1. **New Page**: Create component in `src/pages/`
2. **New Component**: Create in `src/components/`
3. **New API Call**: Add to `src/services/api.js`
4. **New Styles**: Add to `src/styles/App.css`
5. **New Route**: Update `src/App.js`

### Code Style

- Use functional components with hooks
- Keep components small and focused
- Extract reusable logic to custom hooks
- Use meaningful variable names
- Add comments for complex logic

## License

MIT

## Author

Kailash Ramakrishnan
