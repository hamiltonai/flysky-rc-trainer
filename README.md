# FlySky NB4+ Pro RC Controller Training App

A web-based application for RC controller reaction training and calibration, designed for the FlySky NB4+ Pro controller.

## Project Structure

```
├── pythonApp/          # Original Python application
│   ├── throttle.py     # Main game logic
│   └── config.json     # Configuration file
├── web/                # React web application
│   ├── src/            # React source code
│   ├── public/         # Static files
│   └── package.json    # Dependencies
└── WEB_MIGRATION_PLAN.md  # Detailed migration plan to web version
```

## Getting Started

### Python Application (Current)

1. Create virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

2. Install dependencies:
   ```bash
   pip install pygame  # Add other dependencies as needed
   ```

3. Run the application:
   ```bash
   python pythonApp/throttle.py
   ```

### Web Application (In Development)

1. Navigate to web directory:
   ```bash
   cd web
   ```

2. Install dependencies:
   ```bash
   npm install
   ```

3. Start development server:
   ```bash
   npm start
   ```

## Migration Plan

See [WEB_MIGRATION_PLAN.md](./WEB_MIGRATION_PLAN.md) for the comprehensive plan to migrate this application to a web-based architecture with AWS deployment.

### Key Features (Planned)

- **USB Controller Configuration**: Configure and calibrate FlySky NB4+ Pro via web interface
- **Multiple Training Modes**: Steering, throttle, brake, and hold-value reaction training
- **Real-time Performance Tracking**: Live feedback and detailed analytics
- **Cloud Deployment**: Hosted on AWS (CloudFront + S3 + App Runner)
- **Cross-platform Support**: Works on Windows, macOS, and Linux via bridge agent

## Technology Stack

### Current (Python App)
- Python 3.10+
- Pygame for controller input and rendering

### Planned (Web Version)
- **Frontend**: React 18+, WebSocket, Tailwind CSS
- **Backend**: FastAPI (Python), WebSocket support
- **Bridge Agent**: Electron or Tauri for USB controller access
- **Database**: DynamoDB or PostgreSQL
- **Deployment**: AWS (CloudFront, S3, App Runner)

## Documentation

- [WEB_MIGRATION_PLAN.md](./WEB_MIGRATION_PLAN.md) - Complete migration strategy and implementation plan

## License

Private Project

## Contact

For questions or contributions, please contact the repository owner.
