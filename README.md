# FastAPI + Pipecat + Ray Deployment

This repository contains a **containerized deployment** for a real-time AI service built using **FastAPI**, **Pipecat**, and **Ray**.
It is designed for **low-latency audio / streaming workflows**, scalable execution, and production-friendly Docker builds.

---

## 🧩 Tech Stack

* **FastAPI** – API layer and request handling
* **Pipecat** – Real-time audio / conversation pipeline
* **Ray** – Distributed task execution and scaling
* **Python 3.12**
* **uv** – Fast dependency management and virtual environment handling
* **Docker** – Production-ready containerization

---

## 📦 Project Structure (Typical)

* `server.py` – Application entrypoint (FastAPI app + Pipecat orchestration)
* `config.py` – Environment and runtime configuration
* `bot.py` – Pipecat pipelines and agents
* `services/` – Business logic and integrations
* `Dockerfile` – Container build definition
* `pyproject.toml` / `uv.lock` – Dependency definitions

---

## 🐳 Docker Image Overview

This project uses **Astral’s uv Python base image** for fast, reproducible builds.

Key highlights:

* Python **3.12**
* Bytecode compilation enabled for faster startup
* Dependencies installed from lockfile
* Optimized for ML/audio workloads using OpenBLAS and system libraries

Installed system dependencies include:

* OpenBLAS (numerical workloads)
* libsamplerate (audio processing)
* OpenGL / GLib (media & rendering support)
* libgomp (parallel execution)

## 🔊 Pipecat Integration

Pipecat is used for:

* Real-time audio streaming
* Voice activity detection (VAD)
* Turn detection
* Tool calling and task orchestration

Pipelines are typically:

* Initialized on server startup
* Executed per request or session
* Scaled using Ray actors or tasks

---

## 🌐 FastAPI Usage

FastAPI handles:

* WebSocket or HTTP endpoints
* Streaming responses
* Session lifecycle management
* Health checks and observability endpoints

You can expose:

* `/health` – Service health
* `/ws/:agent_id` – Real-time streaming endpoint

---

## 📈 Scaling with Ray

Ray enables:

* Horizontal scaling of Pipecat pipelines
* Parallel audio or LLM workloads
* Fault-tolerant execution

This setup works with:

* Local Ray runtime
* Remote Ray cluster
* Kubernetes-based Ray deployments

---

