# 🚗 NeuroDrive - Cognitive Mobility Brain Server

An advanced autonomous driving simulation platform combining reinforcement learning, real-time multi-agent traffic simulation, and interactive visualization. NeuroDrive enables training and testing of AI-driven vehicles in realistic urban environments with sophisticated physics modeling and emergency response systems.

**Created for Intel Hackathon 2026**

---

## ✨ Key Features

### 🎮 Interactive Simulation Environment
- **3x3 Grid City Layout**: Realistic urban infrastructure with 9 interconnected junctions
- **35+ AI Vehicles**: Autonomous and manually-controlled vehicles with realistic physics
- **Smart Traffic Lights**: Adaptive control with emergency override capabilities
- **Collision Detection**: Physics-based collision prediction and avoidance
- **Weather System**: Clear, rain, and fog conditions affecting vehicle behavior

### 🤖 Autonomous Vehicle Control
- **PPO Reinforcement Learning**: State-of-the-art Proximal Policy Optimization algorithm
- **Real-time Inference**: Sub-millisecond agent decision-making during simulation
- **Manual Override**: Keyboard control (Arrow keys/WASD) for human intervention
- **Intelligent Driver Model**: Realistic vehicle following and lane change behavior
- **Multi-Agent Training**: Vectorized environment with 35 parallel learning agents

### 🚑 Emergency Response System
- **Green Corridor**: Automatic traffic light override for ambulance routes
- **Priority Routing**: Intelligent path planning for emergency vehicles
- **Real-time Alerts**: Live dashboard notifications for emergency events
- **Safety Monitoring**: Collision avoidance scoring system

### 🌐 Adaptive Scenario Management
- **LLM-Powered Generation**: Uses Ollama for intelligent edge case creation
- **Difficulty Levels**: 10-level difficulty scaling
- **Weather Variations**: Multiple climate conditions
- **Dynamic Traffic**: Adjustable vehicle density and behavior
- **Scenario Library**: Saved and reusable test cases

### 📊 Real-Time Visualization Dashboard
- **Live Canvas Rendering**: 2D visualization of vehicles, traffic lights, and pedestrians
- **Metrics Grid**: Real-time KPIs including safety scores and collision statistics
- **LLM Console**: Scenario descriptions and context
- **RL Controls**: Training configuration and monitoring interface
- **WebSocket Streaming**: Sub-50ms latency live updates

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Frontend (React + Vite)                 │
│  ┌──────────────┬──────────────┬──────────────┬────────┐   │
│  │ LiveSimCanvas│ MetricsGrid  │ LLMConsole   │RL Ctrl │   │
│  └──────────────┴──────────────┴──────────────┴────────┘   │
└────────────────────────┬────────────────────────────────────┘
                         │ WebSocket (Real-time bidirectional)
┌────────────────────────▼────────────────────────────────────┐
│              Backend (FastAPI + Python)                      │
│  ┌──────────────────────────────────────────────────────┐  │
│  │            Simulation Engine (city_simulation.py)     │  │
│  │  ┌──────────────┬────────────┬───────────────────┐   │  │
│  │  │   Vehicle    │ Collision  │  Traffic Lights   │   │  │
│  │  │  Physics     │  Engine    │  & Control        │   │  │
│  │  └──────────────┴────────────┴───────────────────┘   │  │
│  └──────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────┐  │
│  │       Reinforcement Learning Agent (PPO)             │  │
│  │  ┌──────────────────────────────────────────────┐   │  │
│  │  │   Gymnasium Environment   │  Policy Network  │   │  │
│  │  └──────────────────────────────────────────────┘   │  │
│  └──────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  Database & Model Management                         │  │
│  │  ├── SQLite (Persistent State)                       │  │
│  │  └── Trained Models (PPO Weights)                    │  │
│  └──────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

---

## 🛠️ Technology Stack

### Backend
- **Framework**: FastAPI (async, WebSocket support)
- **ML/RL**: PyTorch, Stable-Baselines3 (PPO)
- **Simulation**: Gymnasium, Pygame (physics)
- **Graph**: NetworkX (road network)
- **Database**: SQLite
- **LLM**: Ollama (local model inference)
- **Python**: 3.8+

### Frontend
- **Framework**: React 19.2.6 with Vite 8.0.12
- **Styling**: Tailwind CSS 4.3.0
- **Visualization**: Chart.js 4.5.1 (metrics), Canvas API
- **UI Components**: Lucide React (icons)
- **Real-time**: WebSocket Client

### Models
- **Algorithm**: Proximal Policy Optimization (PPO)
- **Training**: 350,000+ timesteps
- **Checkpoint**: `models/ppo_neurodrive/`

---

## 📋 Prerequisites

- **Python**: 3.8 or higher
- **Node.js**: 18+ with npm
- **Ollama** (optional): For LLM-powered scenario generation
  - Download: [ollama.ai](https://ollama.ai)
  - Models: DeepSeek-R1, Llama3, or Qwen

---

## 🚀 Installation & Setup

### Backend Setup

```bash
cd backend

# Create and activate virtual environment
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Frontend Setup

```bash
cd frontend

# Install Node dependencies
npm install

# Build Tailwind CSS (if needed)
npm run build:css
```

### Optional: Ollama Setup (for LLM features)

```bash
# Install Ollama from ollama.ai
# Pull a model
ollama pull deepseek-r1
# or
ollama pull llama2
```

---

## 🎯 Usage

### Starting the Application

**Terminal 1 - Backend Server:**
```bash
cd backend
python main.py
```
Backend runs on: `http://127.0.0.1:8000`

**Terminal 2 - Frontend Dev Server:**
```bash
cd frontend
npm run dev
```
Frontend runs on: `http://localhost:5173`

Open your browser to `http://localhost:5173` to access the dashboard.

### Training a New RL Agent

```bash
cd backend
python train_agent.py
```

**Parameters** (in `train_agent.py`):
- `total_timesteps`: Training duration (default: 350,000)
- `learning_rate`: Policy learning rate (default: 0.0003)
- `batch_size`: Training batch size (default: 64)

### Evaluating a Trained Model

```bash
cd backend
python evaluate_agent.py
```

Runs 100 evaluation episodes and outputs:
- Average episode reward
- Success rate (collision-free trips)
- Collision statistics
- Performance metrics

---

## 🕹️ Controls

### Keyboard Controls (Manual Vehicle Override)

| Key | Action |
|-----|--------|
| `↑` / `W` | Accelerate |
| `↓` / `S` | Brake |
| `←` / `A` | Lane Change Left |
| `→` / `D` | Lane Change Right |

### Dashboard Controls

- **Difficulty Slider**: 1-10 difficulty scaling
- **Weather Selector**: Clear, Rain, Fog
- **Start Training**: Launch live RL training
- **Reset Simulation**: Clear all vehicles and reset state
- **LLM Scenario Generator**: Create edge case scenarios

---

## 📁 Project Structure

```
car/
├── backend/
│   ├── main.py                          # FastAPI server & WebSocket handlers
│   ├── train_agent.py                   # RL agent training script
│   ├── evaluate_agent.py                # Model evaluation & testing
│   ├── requirements.txt                 # Python dependencies
│   ├── db/
│   │   ├── __init__.py
│   │   ├── database.py                  # SQLite database manager
│   │   └── neurodrive.db                # Database file
│   └── sim/
│       ├── __init__.py
│       ├── city_simulation.py           # Core simulation engine & road network
│       ├── vehicle.py                   # Vehicle physics & kinematics
│       ├── gym_env.py                   # Gymnasium environment wrapper
│       ├── rl_agent.py                  # RL agent manager & inference
│       ├── traffic_light.py             # Traffic light FSM & control
│       ├── collision_engine.py          # Collision detection & prediction
│       ├── green_corridor.py            # Emergency routing system
│       ├── scenario_manager.py          # LLM-based scenario generation
│       └── __init__.py
├── frontend/
│   ├── src/
│   │   ├── App.jsx                      # Main React component
│   │   ├── main.jsx                     # React entry point
│   │   ├── App.css                      # Global styles
│   │   ├── index.css                    # Base styles
│   │   └── components/
│   │       ├── LiveSimCanvas.jsx        # 2D canvas vehicle rendering
│   │       ├── MetricsGrid.jsx          # KPI dashboard
│   │       ├── LLMConsole.jsx           # Scenario display
│   │       └── RLControls.jsx           # Training control panel
│   ├── package.json                     # Node dependencies
│   ├── vite.config.js                   # Vite configuration
│   ├── eslint.config.js                 # Linting rules
│   ├── index.html                       # HTML entry
│   └── public/                          # Static assets
├── models/
│   └── ppo_neurodrive/
│       ├── policy.pth                   # PPO policy network weights
│       ├── policy.optimizer.pth         # Optimizer state
│       ├── pytorch_variables.pth        # Training state
│       ├── system_info.txt              # Training metadata
│       └── ...                          # Additional checkpoints
└── README.md                            # This file
```

---

## 🤖 Reinforcement Learning Details

### Observation Space (8 Features)
| Feature | Type | Range | Description |
|---------|------|-------|-------------|
| Ego Speed | Float | [0, 30] | Current vehicle speed (m/s) |
| Current Lane | Int | [0, 2] | Lane position (0=left, 1=center, 2=right) |
| Lead Vehicle Distance | Float | [0, 100] | Meters to vehicle ahead |
| Lead Vehicle Rel. Speed | Float | [-20, 20] | Relative speed difference (m/s) |
| Traffic Light Distance | Float | [0, 150] | Meters to next traffic light |
| Traffic Light Status | Int | [0, 2] | 0=Red, 1=Yellow, 2=Green |
| Weather Condition | Int | [0, 2] | 0=Clear, 1=Rain, 2=Fog |
| Collision Risk | Bool | [0, 1] | Collision prediction flag |

### Action Space (5 Discrete Actions)
```
0: Brake (decelerate at -2 m/s²)
1: Maintain Speed
2: Accelerate (accelerate at +1.5 m/s²)
3: Lane Change Left
4: Lane Change Right
```

### Training Configuration
- **Algorithm**: PPO (Proximal Policy Optimization)
- **Policy Network**: MLP with [64, 64] neurons
- **Learning Rate**: 0.0003 (linear decay)
- **Batch Size**: 64
- **N-Steps**: 512 (trajectory collection)
- **Gamma (γ)**: 0.99 (discount factor)
- **Lambda (λ)**: 0.95 (GAE parameter)
- **Clip Range**: 0.2 (PPO clipping epsilon)
- **Total Timesteps**: 350,000+
- **Vectorized Envs**: 35 parallel agents

### Reward Function
```python
reward = -collision_penalty (if collision)
       + lane_change_reward (if safe lane change)
       + efficiency_bonus (based on speed)
       + traffic_light_bonus (if crossing on green)
       - idling_penalty (if stopped too long)
```

---

## 📊 Metrics & Monitoring

### Real-Time Dashboard Metrics

1. **Safety Score**: Percentage of collision-free timesteps
2. **Collisions Avoided**: Count of prevented collisions
3. **Emergency Trips**: Number of ambulance routes completed
4. **Active Vehicles**: Current count of vehicles in simulation
5. **Training Progress**: Episodes trained, reward trends
6. **Average Speed**: Fleet-wide speed statistics

### Evaluation Metrics (via `evaluate_agent.py`)

- **Success Rate**: % of collision-free evaluation episodes
- **Average Reward**: Mean episode reward
- **Collision Rate**: Collisions per episode
- **Completion Time**: Average trip duration
- **Safety Index**: Weighted safety metric

---

## 🔄 Data Flow

```
User Input (Dashboard)
    ↓
    ├→ Manual Controls → WebSocket → Backend → Vehicle Physics
    ├→ Training Request → WebSocket → Backend → RL Agent Training
    └→ Scenario Prompt → WebSocket → Backend → LLM Scenario Gen
    
Simulation Loop (Backend)
    ↓
    ├→ Update Vehicle Physics
    ├→ RL Agent Inference (for autonomous vehicles)
    ├→ Traffic Light Control
    ├→ Collision Detection
    └→ Metrics Calculation
    
Real-Time Streaming (WebSocket)
    ↓
    ├→ Vehicle Positions & States
    ├→ Traffic Light Status
    ├→ Metrics Update
    └→ Alert Notifications
    ↓
Frontend Rendering (React)
    ├→ Canvas Rendering (vehicles, roads, lights)
    ├→ Charts Update (metrics)
    └→ Console Log (LLM output)
```

---

## 🧪 Testing & Validation

### Running Tests

```bash
# Evaluate trained model
cd backend
python evaluate_agent.py

# Check simulation stability
python -c "from sim.city_simulation import CitySimulation; sim = CitySimulation(); print('Simulation initialized successfully')"
```

### Common Issues & Solutions

| Issue | Solution |
|-------|----------|
| WebSocket connection refused | Ensure backend is running on `127.0.0.1:8000` |
| Missing PyTorch | Run `pip install torch torchvision torchaudio` |
| Ollama not found | Install from ollama.ai or disable LLM features |
| Frontend builds slowly | Clear `.vite` cache: `rm -rf node_modules/.vite` |
| CUDA/GPU not detected | Falls back to CPU automatically |

---

## 🎓 Learning Resources

### RL Concepts
- [Stable Baselines3 Docs](https://stable-baselines3.readthedocs.io/)
- [PPO Paper](https://arxiv.org/abs/1707.06347)
- [OpenAI Gymnasium](https://gymnasium.farama.org/)

### Autonomous Driving
- [Intelligent Driver Model (IDM)](https://en.wikipedia.org/wiki/Intelligent_driver_model)
- [SUMO Traffic Simulation](https://sumo.dlr.de/)

### FastAPI & WebSocket
- [FastAPI WebSocket Docs](https://fastapi.tiangolo.com/advanced/websockets/)
- [Real-time Web Apps](https://fastapi.tiangolo.com/advanced/websockets/)

---

## 🤝 Contributing

Contributions are welcome! Areas for improvement:
- [ ] Advanced traffic scenarios (roundabouts, highways)
- [ ] Multi-agent coordination learning
- [ ] Imitation learning from human driving
- [ ] 3D visualization support
- [ ] Distributed training across multiple nodes
- [ ] Additional vehicle dynamics models

---

## 📝 License

This project is part of the Intel Hackathon 2026. Check with the organizers for licensing details.

---

## 👥 Authors

- **Backend/Simulation**: RL Agent Development Team
- **Frontend/Dashboard**: UI/UX Development Team
- **ML Research**: NeuroDrive Research Lab

---

## 📞 Support

For issues or questions:
1. Check the [Common Issues & Solutions](#common-issues--solutions) section
2. Review logs in backend console
3. Check network connectivity (WebSocket)
4. Verify all dependencies are installed

---

## 🎯 Future Roadmap

- [ ] Multi-agent cooperative learning
- [ ] Transfer learning from real-world data
- [ ] Hardware-in-the-loop testing
- [ ] Advanced LLM integration for naturalistic driving
- [ ] Performance optimization for 100+ vehicles
- [ ] Cloud deployment support
- [ ] Mobile dashboard app

---

**Happy coding! 🚀 Let's build the future of autonomous driving! 🚗**
