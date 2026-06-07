import asyncio
import json
import logging
import time
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional

from backend.sim.city_simulation import CitySimulation
from backend.sim.scenario_manager import ScenarioManager
from backend.sim.rl_agent import RLAgentManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("MainServer")

app = FastAPI(title="NeuroDrive Cognitive Mobility Brain Server")

# Configure CORS for React client
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Core singletons
sim = CitySimulation()
sim.reset()
scenario_manager = ScenarioManager()
rl_manager = RLAgentManager(simulation_instance=sim)

# Session and AI configuration state
session_state = {
    "is_active": False,
    "duration_seconds": 900,
    "elapsed_seconds": 0,
    "start_time": 0.0,
    "version": 1,
}
all_agents_rl = False  # Global toggle for AI driving of all 35+ cars in background loop
main_loop = None  # Global reference to main asyncio loop for training thread callback

# WebSocket Connection Manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"New client connected. Total clients: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(f"Client disconnected. Total clients: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        dead_connections = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                dead_connections.append(connection)
                
        for dead in dead_connections:
            self.disconnect(dead)

manager = ConnectionManager()

# Input Schemas
class WeatherRequest(BaseModel):
    weather: str

class ScenarioRequest(BaseModel):
    prompt: Optional[str] = None
    model: Optional[str] = "llama3"

class TrainRequest(BaseModel):
    timesteps: Optional[int] = 10000

class SessionStartRequest(BaseModel):
    duration_minutes: Optional[float] = 15.0

class ConfigRequest(BaseModel):
    all_agents_rl: bool

# Live State Payload Helper
def get_live_state_payload():
    vehicle_list = []
    for v in sim.vehicles:
        vehicle_list.append({
            "id": v.id,
            "type": v.type,
            "x": round(v.x, 1),
            "y": round(v.y, 1),
            "angle": round(v.angle, 3),
            "speed": round(v.speed, 1),
            "lane": v.current_lane,
            "color": v.color,
            "state": v.state,
            "risk": v.collision_risk,
            "ttc": v.time_to_collision
        })
        
    ped_list = []
    for p in sim.pedestrians:
        ped_list.append({
            "id": p["id"],
            "x": round(p["x"], 1),
            "y": round(p["y"], 1)
        })
        
    light_list = []
    for j_id, junction in sim.network.junctions.items():
        pos = sim.network.nodes[j_id]
        incoming_signals = {}
        for edge_id, edge in sim.network.edges.items():
            if edge["to"] == j_id:
                incoming_signals[edge_id] = junction.get_signal_state(edge_id, edge["incoming_direction"])
                
        light_list.append({
            "id": j_id,
            "x": pos[0],
            "y": pos[1],
            "state": junction.state,
            "signals": incoming_signals
        })
        
    return {
        "weather": sim.weather,
        "vehicles": vehicle_list,
        "pedestrians": ped_list,
        "lights": light_list,
        "alerts": sim.active_alerts,
        "metrics": {
            "collisions_avoided": sim.collisions_avoided_count,
            "safety_score": round(sim.get_survival_rate(), 1),  # map safety score to our new dynamic survival rate!
            "emergency_trips": sim.emergency_trips,
            "active_vehicles": len(sim.vehicles),
            "difficulty": sim.target_difficulty,
            "session_active": session_state["is_active"],
            "session_time_left": max(0, session_state["duration_seconds"] - session_state["elapsed_seconds"])
        }
    }

def broadcast_sync():
    """
    Sync broadcast helper to be called from the RL training thread's VecEnv wrapper.
    It schedules the async broadcast task on the main running event loop.
    """
    global main_loop
    payload = get_live_state_payload()
    if main_loop and main_loop.is_running():
        asyncio.run_coroutine_threadsafe(manager.broadcast(payload), main_loop)

# Session Countdown Timer Task
async def session_timer_task(duration_secs):
    session_state["version"] += 1
    for sec in range(1, duration_secs + 1):
        if not session_state["is_active"]:
            break
        await asyncio.sleep(1.0)
        session_state["elapsed_seconds"] = sec
        
    session_state["is_active"] = False
    logger.info("Simulation training session completed.")

# API Routes
@app.get("/api/status")
async def get_status():
    return {
        "status": "online",
        "weather": sim.weather,
        "active_vehicles": len(sim.vehicles),
        "collisions_avoided": sim.collisions_avoided_count,
        "emergency_trips": sim.emergency_trips,
        "survival_rate": round(sim.get_survival_rate(), 1),
        "difficulty": sim.target_difficulty
    }

@app.post("/api/reset")
async def reset_simulation():
    sim.reset()
    return {"message": "Simulation reset successfully."}

@app.post("/api/spawn-ambulance")
async def spawn_ambulance():
    amb = sim.spawn_ambulance()
    if amb:
        return {"message": "Ambulance spawned successfully.", "id": amb.id}
    raise HTTPException(status_code=400, detail="Failed to spawn ambulance. Road network full or congested.")

@app.post("/api/spawn-pedestrian")
async def spawn_pedestrian():
    sim.spawn_pedestrian()
    return {"message": "Pedestrian spawned successfully."}

@app.post("/api/weather")
async def set_weather(req: WeatherRequest):
    if req.weather not in ["clear", "rain", "fog"]:
        raise HTTPException(status_code=400, detail="Invalid weather value.")
    sim.weather = req.weather
    return {"message": f"Weather set to {req.weather}."}

@app.post("/api/generate-scenario")
async def trigger_llm_scenario(req: ScenarioRequest):
    # Call Ollama to generate an edge-case instruction
    model_to_use = req.model if req.model else "llama3"
    scenario = await scenario_manager.generate_scenario(custom_prompt=req.prompt, model_name=model_to_use)
    
    # Inject it into our running simulation state
    sim.weather = scenario["weather"]
    
    # Apply hazard triggers
    hazard = scenario["hazard"]
    if hazard == "pedestrian crossing":
        sim.spawn_pedestrian()
    elif hazard == "ambulance approaching":
        sim.spawn_ambulance()
    elif hazard == "roadblock":
        if len(sim.vehicles) > 0:
            target_edge = "J_1_2_to_J_2_2"
            blocker = sim.spawn_random_vehicle("roadblock_car", force=True)
            if blocker:
                blocker.current_edge = target_edge
                blocker.position_s = 60.0
                blocker.speed = 0.0
                blocker.target_speed = 0.0
                blocker.state = "collision"
    elif hazard == "signal failure":
        if "J_2_2" in sim.network.junctions:
            junction = sim.network.junctions["J_2_2"]
            for edge_id in junction.overrides or sim.network.edges:
                if edge_id.endswith("_to_J_2_2"):
                    junction.set_override(edge_id, "yellow")

    return {
        "message": "LLM Edge case scenario injected successfully.",
        "scenario": scenario
    }

# Session Management Routes
@app.post("/api/session/start")
async def start_session(req: SessionStartRequest):
    if session_state["is_active"]:
        return {"message": "Session already active."}
        
    duration_secs = int(req.duration_minutes * 60)
    session_state["is_active"] = True
    session_state["duration_seconds"] = duration_secs
    session_state["elapsed_seconds"] = 0
    session_state["start_time"] = time.time()
    
    # 10Hz step rate over 35 active agents
    total_steps = duration_secs * 10 * 35
    
    # Start training in background thread wrapping the live simulation singleton
    rl_manager.start_training(total_timesteps=total_steps, broadcast_callback=broadcast_sync)
    
    # Start the session countdown task
    asyncio.create_task(session_timer_task(duration_secs))
    
    return {
        "message": f"Session started for {req.duration_minutes} minutes.",
        "total_timesteps": total_steps
    }

@app.post("/api/session/stop")
async def stop_session():
    if not session_state["is_active"]:
        return {"message": "No active session."}
        
    session_state["is_active"] = False
    return {"message": "Session stop command sent."}

@app.get("/api/session/status")
async def get_session_status():
    return {
        "is_active": session_state["is_active"],
        "time_left": max(0, session_state["duration_seconds"] - session_state["elapsed_seconds"]),
        "difficulty": sim.target_difficulty,
        "survival_rate": round(sim.get_survival_rate(), 1),
        "all_agents_rl": all_agents_rl,
        "version": session_state["version"],
        "is_training": rl_manager.is_training
    }

@app.post("/api/config")
async def update_config(req: ConfigRequest):
    global all_agents_rl
    all_agents_rl = req.all_agents_rl
    return {"message": f"AI driving set to {all_agents_rl}."}

@app.get("/api/config")
async def get_config():
    return {"all_agents_rl": all_agents_rl}

@app.get("/api/metrics")
async def get_metrics():
    return sim.db.get_metrics_history(limit=50)

@app.get("/api/db-logs")
async def get_db_logs():
    return sim.db.get_recent_logs(limit=100)

@app.websocket("/ws/sim")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            cmd = json.loads(data)
            action_type = cmd.get("action")
            
            if action_type == "spawn_ambulance":
                sim.spawn_ambulance()
            elif action_type == "weather":
                sim.weather = cmd.get("value", "clear")
            elif action_type == "reset":
                sim.reset()
            elif action_type == "manual_control":
                # Steer/accelerate ego agent manually
                ego = sim.get_vehicle("ego_agent")
                if ego:
                    val = cmd.get("value")
                    if val == "brake":
                        ego.target_action = 0
                    elif val == "accelerate":
                        ego.target_action = 1
                    elif val == "left":
                        ego.change_lane("left", num_lanes=2)
                    elif val == "right":
                        ego.change_lane("right", num_lanes=2)
                    elif val == "maintain":
                        ego.target_action = 4
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {str(e)}")
        manager.disconnect(websocket)

# Background simulation update loop (30 FPS)
async def sim_loop():
    logger.info("Starting background simulation loop at 30Hz...")
    dt = 1.0 / 30.0
    
    while True:
        try:
            # If training is active, the PPO thread's env.step_wait() drives the simulation.
            # We sleep and yield control to avoid double-stepping the simulator.
            if rl_manager.is_training:
                await asyncio.sleep(0.1)
                continue
                
            # If all_agents_rl is toggled, query the PPO model for actions for ALL active standard vehicles
            if all_agents_rl:
                for v in sim.vehicles:
                    if v.id == "ambulance" or v.state == "collision":
                        continue
                        
                    # Calculate observation vector matching gym_env.py
                    speed = min(v.speed / 40.0, 1.5)
                    lane = float(v.current_lane)
                    lead_veh, lead_dist = sim.find_leading_vehicle(v)
                    norm_lead_dist = min(lead_dist / 200.0, 1.0) if lead_dist is not None else 1.0
                    rel_speed = 0.0
                    if lead_dist is not None and lead_veh is not None:
                        rel_speed = max(-1.0, min((lead_veh.speed - v.speed) / 20.0, 1.0))
                    dist_sig, sig_state = sim.find_next_traffic_light(v)
                    norm_dist_sig = min(dist_sig / 200.0, 1.0) if dist_sig is not None else 1.0
                    sig_val = 0.0
                    if sig_state == "yellow":
                        sig_val = 0.5
                    elif sig_state == "red":
                        sig_val = 1.0
                    weather_val = 0.0
                    if sim.weather == "rain":
                        weather_val = 0.5
                    elif sim.weather == "fog":
                        weather_val = 1.0
                    risk_val = min(v.collision_risk / 100.0, 1.0)
                    
                    obs = [speed, lane, norm_lead_dist, rel_speed, norm_dist_sig, sig_val, weather_val, risk_val]
                    action = rl_manager.get_action(obs)
                    
                    v.is_rl = True
                    if action == 2:
                        v.change_lane("left", num_lanes=2)
                        v.target_action = None
                    elif action == 3:
                        v.change_lane("right", num_lanes=2)
                        v.target_action = None
                    else:
                        v.target_action = action
            else:
                # Ensure standard vehicles revert to IDM control when all_agents_rl is toggled off
                for v in sim.vehicles:
                    if v.id != "ego_agent" and not v.id.startswith("car_rl"):
                        v.is_rl = False
                        v.target_action = None

            # Advance simulation clock tick
            sim.step(dt)
            
            # Broadcast the live state payload
            payload = get_live_state_payload()
            await manager.broadcast(payload)
            
        except Exception as e:
            logger.error(f"Error in background simulation loop: {str(e)}")
            
        await asyncio.sleep(dt)

# Background adaptive LLM scenario generator
async def adaptive_scenario_loop():
    logger.info("Starting background adaptive LLM scenario loop...")
    await asyncio.sleep(5.0)  # Wait for sim startup
    
    while True:
        try:
            # Query LLM only if training or AI control is active
            if session_state["is_active"] or all_agents_rl:
                diff = sim.target_difficulty
                prompt = (
                    f"Generate a highly realistic traffic edge case with a difficulty rating of exactly {diff}/10. "
                    f"Provide weather and a hazard. Return ONLY a JSON object."
                )
                logger.info(f"Querying local Llama 3 for adaptive scenario. Difficulty: {diff}/10...")
                scenario = await scenario_manager.generate_scenario(custom_prompt=prompt, model_name="llama3")
                
                # Apply scenario
                sim.weather = scenario["weather"]
                hazard = scenario["hazard"]
                if hazard == "pedestrian crossing":
                    sim.spawn_pedestrian()
                elif hazard == "ambulance approaching":
                    sim.spawn_ambulance()
                elif hazard == "roadblock":
                    if len(sim.vehicles) > 0:
                        target_edge = "J_1_2_to_J_2_2"
                        blocker = sim.spawn_random_vehicle("roadblock_car", force=True)
                        if blocker:
                            blocker.current_edge = target_edge
                            blocker.position_s = 60.0
                            blocker.speed = 0.0
                            blocker.target_speed = 0.0
                            blocker.state = "collision"
                elif hazard == "signal failure":
                    if "J_2_2" in sim.network.junctions:
                        junction = sim.network.junctions["J_2_2"]
                        for edge_id in junction.overrides or sim.network.edges:
                            if edge_id.endswith("_to_J_2_2"):
                                junction.set_override(edge_id, "yellow")
                                
                logger.info(f"Injected adaptive scenario: {scenario.get('description')}")
        except Exception as e:
            logger.error(f"Error in adaptive scenario loop: {str(e)}")
            
        await asyncio.sleep(40.0)

# Register background task runners on startup
@app.on_event("startup")
async def startup_event():
    global main_loop
    main_loop = asyncio.get_running_loop()
    asyncio.create_task(sim_loop())
    asyncio.create_task(adaptive_scenario_loop())
