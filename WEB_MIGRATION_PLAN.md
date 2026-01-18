# FlySky NB4+ Pro Controller Web App Migration Plan

**Project:** Converting Python RC Reaction Training App to Web-Based Application
**Target Deployment:** AWS (CloudFront + S3 or App Runner)
**Date:** January 17, 2026

---

## Executive Summary

This plan outlines the migration of your local Python-based RC controller training application (using FlySky NB4+ Pro) to a web-based architecture. The web version will enable USB controller configuration and gameplay through a browser, deployable on AWS infrastructure.

---

## Current Architecture Analysis

### Existing Components

**Python Application (`throttle.py` - 1,535 lines)**
- **Framework:** Pygame for controller input and rendering
- **Controller Interface:** Direct USB joystick access via Pygame
- **Features:**
  - Live controller calibration (axis 0: steering, axis 1: throttle/brake)
  - Multiple game modes: steering, throttle, brake, hold-value training
  - Real-time reaction training with configurable rounds
  - CSV data logging for performance tracking
  - Optional OpenAI integration for AI analysis
  - Visual feedback with Pygame rendering

**React Web App (Basic starter)**
- Currently a placeholder React application
- No controller integration yet
- Ready for AWS deployment structure

### Key Technical Challenges

1. **USB Controller Access:** Web browsers have limited USB device access
2. **Real-time Performance:** Game requires low-latency input processing
3. **Cross-platform Compatibility:** Must work on various browsers/OS combinations
4. **State Management:** Calibration data, game state, and session tracking

---

## Proposed Web Architecture

### Architecture Option A: Hybrid (Recommended)

**Components:**

1. **Frontend (React SPA)**
   - Browser-based UI for game visualization
   - Real-time display updates via WebSocket
   - Configuration interface
   - Results dashboard and analytics
   - Deployed on CloudFront + S3

2. **Backend Service (FastAPI/Python)**
   - WebSocket server for real-time communication
   - Controller input processing (reuses existing Python logic)
   - Game state management
   - Session and results storage
   - Deployed on AWS App Runner or ECS

3. **Local Bridge Agent (Electron/Tauri)**
   - Small desktop application
   - Direct USB controller access
   - Forwards controller data to backend via WebSocket
   - Auto-discovery of backend endpoint
   - Platform-specific builds (Windows, macOS, Linux)

**Data Flow:**
```
FlySky NB4+ Pro → Local Bridge Agent → WebSocket → Backend (App Runner)
                                                         ↓
                                                    WebSocket
                                                         ↓
                                              Frontend (CloudFront)
```

**Advantages:**
- Reuses existing Python controller logic
- Low latency with local bridge
- Scalable backend for multiple users
- Professional web interface
- Cross-platform support

**Disadvantages:**
- Requires local bridge installation
- Slightly more complex deployment

---

### Architecture Option B: Web-Only (WebUSB API)

**Components:**

1. **Frontend (React SPA)**
   - WebUSB API for direct controller access
   - All game logic in JavaScript/TypeScript
   - Local storage for calibration/results
   - Deployed on CloudFront + S3

2. **Optional Backend (Minimal)**
   - Analytics collection endpoint
   - Results aggregation
   - AI analysis API (optional)
   - Deployed on Lambda + API Gateway

**Data Flow:**
```
FlySky NB4+ Pro → WebUSB API → React App (CloudFront)
                                      ↓
                              Optional Backend (Lambda)
```

**Advantages:**
- Pure web solution (no installation)
- Simpler architecture
- Lower infrastructure costs
- Instant access via URL

**Disadvantages:**
- WebUSB has browser/OS limitations
- Must rewrite Python logic in JavaScript
- Controller compatibility issues possible
- Chrome/Edge only (no Firefox/Safari support)

---

### Architecture Option C: Full Backend Processing

**Components:**

1. **Frontend (React SPA)**
   - Minimal UI with game visualization
   - WebSocket client only
   - Deployed on CloudFront + S3

2. **Backend Service (Python/FastAPI)**
   - All game logic server-side
   - Controller input processing
   - Real-time game state broadcast
   - Deployed on App Runner

3. **Local USB Bridge (Python Script)**
   - Lightweight Python script
   - Direct controller access via existing code
   - WebSocket client to backend
   - Simple pip install deployment

**Data Flow:**
```
FlySky NB4+ Pro → Local Python Script → WebSocket → Backend → WebSocket → Frontend
```

**Advantages:**
- Minimal Python script installation
- Reuses 100% of existing Python logic
- Centralized game processing
- Easy updates (backend-only)

**Disadvantages:**
- Requires Python installation on client
- Network dependency for all actions
- Higher latency than hybrid approach

---

## Recommended Approach: Option A (Hybrid)

**Rationale:**
- Best balance of performance and user experience
- Professional desktop bridge application
- Reuses proven Python controller logic
- Scalable for future enhancements
- Native feel with web convenience

---

## Detailed Implementation Plan

### Phase 1: Backend API Development

**Technology Stack:**
- FastAPI (Python web framework)
- WebSockets for real-time communication
- PostgreSQL or DynamoDB for data storage
- Redis for session management (optional)

**Tasks:**

1. **Setup FastAPI Project**
   - Create project structure
   - Configure environment management
   - Setup logging and monitoring

2. **Port Game Logic**
   - Extract core game classes from `throttle.py`
   - Remove Pygame rendering dependencies
   - Create WebSocket message protocol
   - Implement game state machine

3. **Controller Data Processing**
   - Calibration API endpoints
   - Real-time input processing
   - Value normalization and validation

4. **Game Modes Implementation**
   - Steering reaction mode
   - Throttle reaction mode
   - Brake reaction mode
   - Hold-value mode with all variations

5. **Session Management**
   - User session tracking
   - Game state persistence
   - Results storage and retrieval
   - CSV export functionality

6. **API Endpoints**
   ```
   WebSocket:
   - /ws/game - Real-time game updates
   - /ws/controller - Controller input stream

   REST:
   - POST /api/calibration/start
   - POST /api/calibration/save
   - POST /api/game/start
   - GET /api/game/results
   - POST /api/export/csv
   - POST /api/analysis/ai (optional)
   ```

**File Structure:**
```
backend/
├── app/
│   ├── main.py
│   ├── websocket.py
│   ├── models/
│   │   ├── game.py
│   │   ├── controller.py
│   │   └── session.py
│   ├── services/
│   │   ├── game_engine.py
│   │   ├── calibration.py
│   │   └── analytics.py
│   ├── api/
│   │   ├── routes.py
│   │   └── schemas.py
│   └── core/
│       ├── config.py
│       └── database.py
├── requirements.txt
├── Dockerfile
└── README.md
```

---

### Phase 2: Local Bridge Agent Development

**Technology Stack:**
- Electron or Tauri (cross-platform desktop framework)
- Node.js for Electron, or Rust for Tauri
- node-hid or equivalent for USB access

**Tasks:**

1. **Setup Desktop Application Framework**
   - Choose between Electron (easier, larger) or Tauri (faster, smaller)
   - Configure build pipeline for Windows, macOS, Linux

2. **USB Controller Interface**
   - Detect FlySky NB4+ Pro controller
   - Read raw axis and button data
   - Handle connection/disconnection events

3. **WebSocket Client**
   - Connect to backend endpoint
   - Auto-discovery of backend URL (configurable)
   - Reconnection logic with exponential backoff
   - Send controller data stream

4. **Minimal UI**
   - Connection status indicator
   - Backend URL configuration
   - Controller detection status
   - System tray integration

5. **Platform-Specific Builds**
   - Windows: .exe installer
   - macOS: .dmg with signed application
   - Linux: .AppImage or .deb

**File Structure:**
```
bridge-agent/
├── src/
│   ├── main.js (or main.rs for Tauri)
│   ├── controller.js
│   ├── websocket.js
│   └── ui/
│       ├── index.html
│       └── styles.css
├── package.json
├── electron-builder.json
└── README.md
```

---

### Phase 3: Frontend Development

**Technology Stack:**
- React 18+
- WebSocket client (native or socket.io-client)
- Recharts or D3.js for data visualization
- Tailwind CSS for styling
- Zustand or Redux for state management

**Tasks:**

1. **Setup React Project**
   - Enhance existing React starter
   - Configure routing (React Router)
   - Setup state management
   - Configure build optimization

2. **WebSocket Integration**
   - Connect to backend WebSocket
   - Handle reconnection logic
   - Real-time state updates

3. **Controller Configuration UI**
   - Calibration wizard interface
   - Live controller value display
   - Save/load calibration profiles

4. **Game Mode Selection**
   - Menu with mode selection
   - Game settings configuration
   - Round count, timing adjustments

5. **Game Visualization**
   - Real-time target display
   - Current value indicator
   - Timer and progress display
   - Visual feedback for hits/misses

6. **Results Dashboard**
   - Round-by-round breakdown
   - Performance statistics
   - Charts and graphs
   - Export functionality
   - Optional AI analysis display

7. **Responsive Design**
   - Desktop-optimized (primary)
   - Tablet support
   - Mobile fallback (view-only mode)

**Component Structure:**
```
src/
├── components/
│   ├── Calibration/
│   │   ├── CalibrationWizard.jsx
│   │   └── LiveValueDisplay.jsx
│   ├── Game/
│   │   ├── GameCanvas.jsx
│   │   ├── TargetDisplay.jsx
│   │   ├── Timer.jsx
│   │   └── ModeSelector.jsx
│   ├── Results/
│   │   ├── ResultsDashboard.jsx
│   │   ├── PerformanceChart.jsx
│   │   └── ExportButton.jsx
│   └── Common/
│       ├── ConnectionStatus.jsx
│       └── Header.jsx
├── hooks/
│   ├── useWebSocket.js
│   └── useGameState.js
├── services/
│   ├── websocket.js
│   └── api.js
├── store/
│   └── gameStore.js
├── App.jsx
└── index.js
```

---

### Phase 4: AWS Deployment Setup

#### Option 1: CloudFront + S3 (Frontend) + App Runner (Backend)

**Recommended for:** Easy management, auto-scaling, managed infrastructure

**Frontend Deployment (CloudFront + S3):**

1. **S3 Bucket Setup**
   ```bash
   # Create S3 bucket
   aws s3 mb s3://rc-trainer-frontend

   # Enable static website hosting
   aws s3 website s3://rc-trainer-frontend \
     --index-document index.html \
     --error-document index.html

   # Upload build files
   npm run build
   aws s3 sync ./build s3://rc-trainer-frontend --delete
   ```

2. **CloudFront Distribution**
   - Create distribution pointing to S3 bucket
   - Configure SSL certificate (ACM)
   - Setup custom domain (Route 53)
   - Enable caching with proper invalidation
   - Configure CORS for API calls

3. **Build & Deploy Script**
   ```bash
   #!/bin/bash
   # deploy-frontend.sh
   npm run build
   aws s3 sync ./build s3://rc-trainer-frontend --delete
   aws cloudfront create-invalidation \
     --distribution-id E1234567890 \
     --paths "/*"
   ```

**Backend Deployment (App Runner):**

1. **Dockerfile**
   ```dockerfile
   FROM python:3.11-slim

   WORKDIR /app

   COPY requirements.txt .
   RUN pip install --no-cache-dir -r requirements.txt

   COPY app/ ./app/

   EXPOSE 8080

   CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
   ```

2. **App Runner Configuration**
   - Create ECR repository for container images
   - Build and push Docker image
   - Create App Runner service
   - Configure auto-scaling (1-10 instances)
   - Setup health checks
   - Configure environment variables

3. **CI/CD Pipeline (GitHub Actions)**
   ```yaml
   name: Deploy Backend

   on:
     push:
       branches: [main]

   jobs:
     deploy:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v3
         - name: Configure AWS credentials
           uses: aws-actions/configure-aws-credentials@v2
         - name: Login to ECR
           run: aws ecr get-login-password | docker login --username AWS
         - name: Build and push
           run: |
             docker build -t rc-trainer-backend .
             docker push $ECR_REGISTRY/rc-trainer-backend:latest
         - name: Deploy to App Runner
           run: aws apprunner update-service --service-arn $SERVICE_ARN
   ```

**Cost Estimate (Monthly):**
- CloudFront: $5-20 (depends on traffic)
- S3: $1-5 (storage + requests)
- App Runner: $25-100 (1-2 instances @ 1 vCPU, 2GB RAM)
- Total: ~$30-125/month

---

#### Option 2: CloudFront + S3 (Frontend) + Lambda + API Gateway (Backend)

**Recommended for:** Low traffic, minimal costs, serverless simplicity

**Frontend:** Same as Option 1

**Backend Deployment (Lambda + API Gateway):**

1. **Lambda Functions**
   - Package FastAPI app with Mangum adapter
   - Deploy as Lambda function
   - Configure memory (512MB-1GB recommended)
   - Set timeout (30 seconds for game operations)

2. **API Gateway**
   - Create HTTP API (not REST API - cheaper)
   - Configure WebSocket API for real-time features
   - Setup custom domain
   - Configure CORS

3. **Deployment**
   ```bash
   # Using AWS SAM
   sam build
   sam deploy --guided
   ```

**Cost Estimate (Monthly):**
- CloudFront: $5-20
- S3: $1-5
- Lambda: $5-20 (depends on requests)
- API Gateway: $3-10
- Total: ~$15-55/month

---

### Phase 5: Database & Storage

**Options:**

1. **Amazon DynamoDB** (Recommended for App Runner/Lambda)
   - NoSQL, serverless, auto-scaling
   - Tables:
     - Users (if authentication added)
     - CalibrationProfiles
     - GameSessions
     - Results

2. **Amazon RDS (PostgreSQL)** (For complex queries)
   - Relational database
   - Better for analytics queries
   - More expensive (~$15-50/month)

3. **S3 for File Storage**
   - CSV exports
   - Session recordings
   - AI analysis results

**Schema Design (DynamoDB Example):**

```
Table: GameSessions
PK: userId#sessionId
SK: timestamp
Attributes:
- mode (steering/throttle/brake/hold)
- calibrationData
- settings (rounds, timing)
- status (in_progress/completed)

Table: Results
PK: userId#sessionId
SK: roundNumber
Attributes:
- targetValue
- actualValue
- difference
- reactionTime
- timestamp
```

---

### Phase 6: Testing & Quality Assurance

**Testing Strategy:**

1. **Backend Testing**
   - Unit tests (pytest)
   - WebSocket integration tests
   - Load testing (Locust)
   - API endpoint tests

2. **Frontend Testing**
   - Component tests (Jest + React Testing Library)
   - E2E tests (Playwright or Cypress)
   - Cross-browser testing

3. **Bridge Agent Testing**
   - USB controller detection tests
   - WebSocket connection reliability
   - Platform-specific testing (Windows, Mac, Linux)

4. **Integration Testing**
   - End-to-end workflow tests
   - Latency measurements
   - Stress testing with multiple concurrent users

---

### Phase 7: Security & Monitoring

**Security Measures:**

1. **Authentication** (Phase 2 enhancement)
   - AWS Cognito for user authentication
   - JWT tokens for API access
   - Secure WebSocket connections (WSS)

2. **API Security**
   - Rate limiting
   - Input validation
   - CORS configuration
   - API key for bridge agent

3. **Data Protection**
   - Encryption at rest (DynamoDB, S3)
   - Encryption in transit (TLS/SSL)
   - No sensitive controller data logging

**Monitoring:**

1. **CloudWatch**
   - Application logs
   - Custom metrics (game sessions, latency)
   - Alarms for errors and high latency

2. **X-Ray**
   - Distributed tracing
   - Performance bottleneck identification

3. **User Analytics**
   - Session tracking
   - Feature usage metrics
   - Performance analytics

---

## Implementation Timeline

### Week 1-2: Backend Development
- Setup FastAPI project
- Port core game logic
- Implement WebSocket communication
- Create REST API endpoints
- Basic testing

### Week 3-4: Bridge Agent Development
- Choose framework (Electron/Tauri)
- Implement USB controller interface
- WebSocket client implementation
- Build platform-specific installers
- Testing on Windows/Mac/Linux

### Week 5-6: Frontend Development
- Enhance React application
- WebSocket integration
- Game visualization components
- Calibration UI
- Results dashboard

### Week 7: AWS Deployment
- Setup AWS infrastructure
- Deploy backend to App Runner
- Deploy frontend to CloudFront + S3
- Configure domains and SSL
- Setup CI/CD pipelines

### Week 8: Testing & Refinement
- Integration testing
- Performance optimization
- Bug fixes
- Documentation
- Beta user testing

**Total Estimated Time:** 6-8 weeks (1-2 developers)

---

## Technical Specifications

### WebSocket Message Protocol

**Controller Data (Bridge → Backend):**
```json
{
  "type": "controller_input",
  "timestamp": 1705500000000,
  "data": {
    "axis0": 0.567,  // raw value
    "axis1": -0.234,
    "buttons": [0, 0, 1, 0]  // button states
  }
}
```

**Game State (Backend → Frontend):**
```json
{
  "type": "game_update",
  "state": "playing",
  "round": 5,
  "totalRounds": 10,
  "targetValue": 75.5,
  "currentValue": 72.3,
  "timeRemaining": 1.5,
  "mode": "steering"
}
```

**Results (Backend → Frontend):**
```json
{
  "type": "round_result",
  "round": 5,
  "target": 75.5,
  "actual": 72.3,
  "difference": 3.2,
  "success": true,
  "reactionTime": 2.1
}
```

### Calibration Data Format

```json
{
  "profileName": "FlySky NB4+ Default",
  "timestamp": "2026-01-17T12:00:00Z",
  "axes": {
    "0": {
      "min": -0.835,
      "max": 0.835,
      "deadzone": 0.05,
      "name": "steering"
    },
    "1": {
      "min": -0.835,
      "max": 0.835,
      "deadzone": 0.05,
      "neutral": 0.0,
      "name": "throttle_brake"
    }
  }
}
```

---

## Configuration Management

### Backend Environment Variables

```env
# App Settings
APP_ENV=production
DEBUG=false
LOG_LEVEL=info

# Database
DATABASE_URL=postgresql://user:pass@host:5432/db
# or for DynamoDB
AWS_REGION=us-east-1
DYNAMODB_TABLE_PREFIX=rc-trainer-

# WebSocket
WS_HEARTBEAT_INTERVAL=30
WS_MAX_CONNECTIONS=1000

# API Keys (optional features)
OPENAI_API_KEY=sk-...

# CORS
ALLOWED_ORIGINS=https://rctrainer.com,https://www.rctrainer.com
```

### Frontend Environment Variables

```env
# API Endpoints
REACT_APP_WS_URL=wss://api.rctrainer.com/ws
REACT_APP_API_URL=https://api.rctrainer.com/api

# Features
REACT_APP_ENABLE_AI_ANALYSIS=true
REACT_APP_ANALYTICS_ID=G-XXXXXXXXXX
```

### Bridge Agent Configuration

```json
{
  "backendUrl": "wss://api.rctrainer.com/ws",
  "reconnectInterval": 5000,
  "heartbeatInterval": 30000,
  "autoStart": true,
  "minimizeToTray": true
}
```

---

## Migration Strategy from Local to Web

### Phase 1: Parallel Running
- Keep local Python app functional
- Build web version alongside
- Test with subset of users

### Phase 2: Feature Parity
- Ensure all game modes work
- Verify calibration accuracy
- Match performance metrics

### Phase 3: Data Migration
- Export existing calibration profiles
- Import into web application
- Migrate historical results (optional)

### Phase 4: Sunset Local App
- Announce web version
- Provide bridge agent download
- Maintain local app for 3 months
- Full transition to web

---

## Future Enhancements

### Phase 2 Features (Post-Launch)

1. **User Accounts & Authentication**
   - AWS Cognito integration
   - Profile management
   - Historical data tracking

2. **Social Features**
   - Leaderboards
   - Challenge mode
   - Share results

3. **Advanced Analytics**
   - Progress tracking over time
   - AI-powered training recommendations
   - Detailed performance insights

4. **Multi-Controller Support**
   - Support other RC controllers
   - Custom controller mapping
   - Virtual controller for testing

5. **Mobile App**
   - React Native mobile version
   - View results on phone
   - Remote training sessions

6. **Coaching Features**
   - Session recording/playback
   - Coach review mode
   - Training programs

---

## Risk Assessment & Mitigation

### Technical Risks

| Risk | Impact | Likelihood | Mitigation |
|------|--------|-----------|------------|
| WebSocket latency too high | High | Low | Optimize message size, use binary protocol, regional endpoints |
| USB controller compatibility | High | Medium | Extensive testing, fallback to generic HID, clear compatibility list |
| Browser crashes with WebGL | Medium | Low | Fallback to Canvas 2D, graceful degradation |
| AWS costs exceed budget | Medium | Medium | Set billing alarms, use auto-scaling limits, monitor usage |
| Bridge agent installation friction | Medium | High | Clear instructions, video tutorial, troubleshooting guide |

### Business Risks

| Risk | Impact | Likelihood | Mitigation |
|------|--------|-----------|------------|
| Low user adoption | High | Medium | Beta testing, gather feedback, marketing strategy |
| Competition from other tools | Medium | Low | Focus on FlySky integration, unique features |
| Maintenance burden | Medium | Medium | Automated testing, monitoring, clear documentation |

---

## Success Metrics

### Technical KPIs
- WebSocket latency < 50ms (p95)
- Frontend load time < 2 seconds
- 99.9% uptime
- < 1% error rate

### User KPIs
- Bridge agent installation success rate > 90%
- Session completion rate > 85%
- User retention (weekly active) > 60%
- Average session length > 10 minutes

### Business KPIs
- AWS monthly costs < $100
- Support tickets < 5/week
- User satisfaction score > 4.5/5

---

## Appendix A: Technology Alternatives

### Backend Framework Alternatives
- **Flask + SocketIO:** Simpler but less performant
- **Django Channels:** More features but heavier
- **Node.js + Express + Socket.io:** JavaScript everywhere but rewrite needed

### Frontend Framework Alternatives
- **Vue.js:** Similar to React, gentler learning curve
- **Svelte:** Smaller bundle size, different paradigm
- **Vanilla JS + Web Components:** Maximum control, more work

### Desktop Bridge Alternatives
- **Python + PyInstaller:** Reuse code but larger binaries
- **Go:** Fast, small binaries, but new codebase
- **Native (C++/Rust):** Maximum performance, high complexity

---

## Appendix B: Sample Code Snippets

### FastAPI WebSocket Handler

```python
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from typing import Dict, List
import asyncio
import json

app = FastAPI()

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, client_id: str):
        await websocket.accept()
        self.active_connections[client_id] = websocket

    def disconnect(self, client_id: str):
        if client_id in self.active_connections:
            del self.active_connections[client_id]

    async def send_message(self, client_id: str, message: dict):
        if client_id in self.active_connections:
            await self.active_connections[client_id].send_json(message)

manager = ConnectionManager()

@app.websocket("/ws/game/{client_id}")
async def websocket_game(websocket: WebSocket, client_id: str):
    await manager.connect(websocket, client_id)
    try:
        while True:
            data = await websocket.receive_json()
            # Process game logic
            response = process_game_update(data)
            await manager.send_message(client_id, response)
    except WebSocketDisconnect:
        manager.disconnect(client_id)
```

### React WebSocket Hook

```javascript
import { useEffect, useRef, useState } from 'react';

export function useWebSocket(url) {
  const [isConnected, setIsConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState(null);
  const ws = useRef(null);

  useEffect(() => {
    ws.current = new WebSocket(url);

    ws.current.onopen = () => setIsConnected(true);
    ws.current.onclose = () => setIsConnected(false);
    ws.current.onmessage = (event) => {
      const data = JSON.parse(event.data);
      setLastMessage(data);
    };

    return () => ws.current?.close();
  }, [url]);

  const sendMessage = (message) => {
    if (ws.current?.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify(message));
    }
  };

  return { isConnected, lastMessage, sendMessage };
}
```

### Electron Main Process (Bridge Agent)

```javascript
const { app, BrowserWindow } = require('electron');
const HID = require('node-hid');
const WebSocket = require('ws');

let mainWindow;
let ws;

// Find FlySky controller
function findController() {
  const devices = HID.devices();
  return devices.find(d =>
    d.vendorId === 0x1234 && // Replace with actual VID
    d.productId === 0x5678   // Replace with actual PID
  );
}

// Connect to backend
function connectBackend() {
  ws = new WebSocket('wss://api.rctrainer.com/ws');

  ws.on('open', () => {
    console.log('Connected to backend');
    startControllerPolling();
  });

  ws.on('close', () => {
    console.log('Disconnected, reconnecting...');
    setTimeout(connectBackend, 5000);
  });
}

// Poll controller and send data
function startControllerPolling() {
  const device = findController();
  if (!device) {
    console.error('Controller not found');
    return;
  }

  const controller = new HID.HID(device.path);

  controller.on('data', (data) => {
    const parsed = parseControllerData(data);
    ws.send(JSON.stringify({
      type: 'controller_input',
      timestamp: Date.now(),
      data: parsed
    }));
  });
}

app.whenReady().then(() => {
  createWindow();
  connectBackend();
});
```

---

## Conclusion

This migration plan provides a comprehensive roadmap for converting your local Python RC controller training application into a professional web-based solution deployable on AWS. The recommended hybrid architecture (Option A) balances performance, user experience, and development complexity.

Key success factors:
1. Reuse existing Python game logic in the backend
2. Provide seamless controller access via bridge agent
3. Deploy on scalable AWS infrastructure
4. Maintain low latency for real-time gameplay
5. Keep infrastructure costs reasonable ($30-125/month)

With an estimated 6-8 week development timeline, this plan positions your application for broader reach while maintaining the precision and responsiveness required for RC controller training.

---

**Next Steps:**
1. Review and approve this plan
2. Set up development environment
3. Begin Phase 1 (Backend Development)
4. Schedule weekly progress reviews
5. Plan beta testing with initial users

---

*Document Version: 1.0*
*Last Updated: January 17, 2026*
