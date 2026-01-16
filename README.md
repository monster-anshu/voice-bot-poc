# Voice Bot POC

A production-ready, scalable voice AI bot platform built with **FastAPI**, **Pipecat**, and a **Worker Pool architecture** for handling real-time voice conversations via WebSocket (PSTN) and WebRTC (LiveKit) transports.

---

## 🏗️ Architecture Overview

This system uses a **pre-warmed worker pool pattern** to eliminate cold start latency and enable efficient resource reuse across multiple concurrent voice sessions.

```mermaid
graph TB
    subgraph "API Layer"
        A[FastAPI Server<br/>main.py]
        B[WebSocket Endpoint<br/>/ws/:agent_id]
        C[WebRTC Endpoint<br/>/webrtc/api/offer]
    end
    
    subgraph "Worker Pool Manager"
        D[ZmqMaster<br/>state/zmq_master.py]
        E[Free Workers Pool]
        F[Busy Workers Pool]
    end
    
    subgraph "Worker Processes"
        G1[Worker 1<br/>state/worker.py]
        G2[Worker 2]
        G3[Worker N]
    end
    
    subgraph "Core Bot Logic"
        H[VoiceBotRunner<br/>core/bot.py]
        I[STT Factory]
        J[LLM Factory]
        K[TTS Factory]
        L[Tools Factory]
    end
    
    subgraph "External Services"
        M[MongoDB]
        N[Redis Cache]
        O[AI Providers<br/>OpenAI, Deepgram, etc.]
        P[LiveKit Server]
    end
    
    A --> D
    B --> D
    C --> D
    D --> E
    D --> F
    E -.reuse.-> G1
    E -.reuse.-> G2
    E -.reuse.-> G3
    G1 --> H
    G2 --> H
    G3 --> H
    H --> I
    H --> J
    H --> K
    H --> L
    H --> M
    H --> N
    H --> O
    C --> P
```

### Key Components

#### 1. **API Layer** ([api/](file:///Users/himanshugunwant/Developer/Acefone/voice-bot-poc/api))
- **WebSocket Endpoint** (`/ws/:agent_id`): PSTN telephony integration with bidirectional audio streaming
- **WebRTC Endpoint** (`/webrtc/api/offer`): LiveKit-based real-time communication
- **Health Endpoint** (`/health`): Worker pool statistics and service health

#### 2. **Worker Pool Architecture** ([state/](file:///Users/himanshugunwant/Developer/Acefone/voice-bot-poc/state))
- **ZmqMaster**: Manages pre-warmed worker processes, dispatches jobs, tracks worker states
- **ZmqAsyncWorker**: Handles voice bot sessions, supports both WebSocket and LiveKit transports
- **ZMQ Router**: Inter-process communication for message forwarding (PSTN use case)

#### 3. **Core Bot** ([core/bot.py](file:///Users/himanshugunwant/Developer/Acefone/voice-bot-poc/core/bot.py))
- **VoiceBotRunner**: Orchestrates the conversation pipeline
- Manages STT → LLM → TTS → Tools flow
- Handles transport-agnostic execution (WebSocket, LiveKit, etc.)

#### 4. **Factories** ([factory/](file:///Users/himanshugunwant/Developer/Acefone/voice-bot-poc/factory))
- **STT Factory**: Speech-to-text providers (Deepgram, Google, etc.)
- **LLM Factory**: Language models (OpenAI, OpenRouter, Google Gemini)
- **TTS Factory**: Text-to-speech engines (ElevenLabs, Cartesia, Sarvam)
- **Tools Factory**: Function calling and integrations

#### 5. **Extended Pipecat Components** ([pipecat_extend/](file:///Users/himanshugunwant/Developer/Acefone/voice-bot-poc/pipecat_extend))
- Custom frames for conversation metadata
- ZeroMQ transport for worker communication
- Custom observers and utilities

---

## 🚀 Tech Stack

| Layer | Technologies |
|-------|-------------|
| **Framework** | FastAPI, Uvicorn |
| **Voice AI** | Pipecat (conversation pipeline framework) |
| **Concurrency** | Worker Pool (ZMQ-based), Asyncio |
| **Database** | MongoDB (Beanie ODM) |
| **Cache** | Redis |
| **Transport** | WebSocket, LiveKit WebRTC |
| **AI Providers** | OpenAI, Deepgram, ElevenLabs, Cartesia, Google, Sarvam |
| **Observability** | OpenTelemetry, Langfuse, New Relic |
| **Dependency Mgmt** | uv (fast Python package installer) |

---

## 📦 Project Structure

```
├── api/                    # API endpoints
│   ├── app.py             # FastAPI app factory
│   ├── websocket.py       # PSTN WebSocket endpoint
│   ├── webrtc.py          # LiveKit WebRTC endpoint
│   └── health.py          # Health check endpoint
├── core/                   # Core bot logic
│   └── bot.py             # VoiceBotRunner orchestrator
├── state/                  # Worker pool state management
│   ├── zmq_master.py      # Worker pool manager
│   ├── worker.py          # Worker process implementation
│   ├── zmq_router.py      # Message routing
│   └── runtime.py         # Global runtime state
├── factory/                # Component factories
│   ├── stt.py             # Speech-to-text factory
│   ├── llm.py             # LLM factory
│   ├── tts.py             # Text-to-speech factory
│   └── tools/             # Tool implementations
├── pipecat_extend/         # Pipecat extensions
│   ├── frame/             # Custom frame types
│   ├── transports/        # Custom transports (ZMQ)
│   ├── observers/         # Custom observers
│   └── services/          # Custom services
├── services/               # Business logic services
│   ├── voice_agent.py     # Voice agent CRUD
│   └── integration.py     # Integration credentials
├── db/                     # Database models
├── config.py               # Configuration management
└── main.py                 # Application entrypoint
```

---

## 🔧 Setup & Installation

### Prerequisites

- **Python 3.12+**
- **uv** (install via `pip install uv`)
- **MongoDB** instance
- **Redis** instance
- API keys for AI providers

### Installation

```bash
# Clone the repository
git clone <your-repo-url>
cd voice-bot-poc

# Install dependencies using uv
make install

# Or manually:
uv venv
uv sync
```

### Configuration

Copy the example environment file and configure:

```bash
cp .env.example .env
```

Required environment variables:

```env
# Worker Pool
RAY_POOL_SIZE=4                # Number of pre-warmed workers

# Database
MONGO_DB_MAIN_URL=mongodb://...
REDIS_CACHE_HOST=localhost
REDIS_CACHE_PORT=6379

# AI Providers (configure based on your setup)
DEEPGRAM_API_KEY=your_key
OPEN_AI_KEY=your_key
ELEVENLABS_API_KEY=your_key

# LiveKit (for WebRTC)
LIVEKIT_URL=wss://your-livekit-server
LIVEKIT_API_KEY=your_key
LIVEKIT_API_SECRET=your_secret

# Observability (optional)
LANGFUSE_PUBLIC_KEY=your_key
LANGFUSE_SECRET_KEY=your_key
```

---

## 🏃 Running the Application

### Development

```bash
make run
```

The server will start on `http://0.0.0.0:3000`.

### Production

```bash
# Using Docker
docker-compose up

# Or build manually
docker build -t voice-bot-poc .
docker run -p 3000:3000 --env-file .env voice-bot-poc
```

---

## 🌐 API Endpoints

### WebSocket (PSTN)

**Endpoint**: `ws://localhost:3000/ws/:voice_agent_id`

Connect telephony providers (Twilio, etc.) for PSTN voice calls.

**Flow**:
1. Client connects via WebSocket
2. Sends audio chunks in real-time
3. Receives bot responses as audio bytes
4. Worker pool handles session lifecycle

---

### WebRTC (LiveKit)

**Endpoint**: `GET /webrtc/api/offer?voice_agent_id=<id>`

**Response**:
```json
{
  "room": "user123_agent_room",
  "token": "eyJhbGc...",
  "url": "wss://livekit-server"
}
```

Use the returned token to connect a LiveKit client for browser/mobile voice calls.

---

### Health Check

**Endpoint**: `GET /health`

**Response**:
```json
{
  "status": "healthy",
  "worker_pool": {
    "free": 3,
    "busy": 1,
    "total": 4
  }
}
```

---

## 🧠 How It Works

### Worker Pool Pattern

**Problem Solved**: Eliminates cold start (2-5s) by pre-warming worker processes.

**How it works**:
1. On startup, `ZmqMaster` spawns `RAY_POOL_SIZE` worker processes
2. Workers initialize DB connections, load models, and register as "ready"
3. On incoming request:
   - API checks for free workers
   - Dispatches job with conversation context
   - Worker executes voice bot session
   - Returns to free pool when done
4. Workers are **reused** across sessions (50-200ms startup instead of 2-5s)

### Dual Transport Support

**WebSocket** (for PSTN):
- Requires message forwarding via ZMQ router
- API forwards audio chunks to worker
- Worker sends bot responses back to API

**LiveKit** (for WebRTC):
- Worker joins LiveKit room directly
- No message forwarding needed
- Simpler execution path

---

## 🛠️ Development

### Code Formatting

```bash
make format
```

### Linting

```bash
make lint
```

---

## 📊 Monitoring & Observability

Integrated with:
- **OpenTelemetry**: Distributed tracing
- **Langfuse**: LLM call tracking
- **New Relic**: APM and performance monitoring

Enable via environment variables in `.env`.

---

## 🔐 Security

- Credentials encrypted using `ENCRYPTION_KEY`
- API keys managed via environment variables
- CORS configured for production use

---

## 🤝 Contributing

Contributions welcome! Please follow the existing code style and run `make format` before submitting PRs.
