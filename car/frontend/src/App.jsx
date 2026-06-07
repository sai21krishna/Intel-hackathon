import React, { useState, useEffect, useRef } from 'react';
import { Shield, Sparkles, Navigation, CloudLightning, Info, ShieldCheck, HeartPulse, RefreshCw } from 'lucide-react';
import LiveSimCanvas from './components/LiveSimCanvas';
import LLMConsole from './components/LLMConsole';
import MetricsGrid from './components/MetricsGrid';
import RLControls from './components/RLControls';

export default function App() {
  const [wsData, setWsData] = useState({
    weather: 'clear',
    vehicles: [],
    pedestrians: [],
    lights: [],
    alerts: {},
    metrics: { collisions_avoided: 0, safety_score: 100, emergency_trips: 0, active_vehicles: 0 }
  });
  
  const [selectedVehicleId, setSelectedVehicleId] = useState(null);
  const [controlMode, setControlMode] = useState('Autonomous (RL)'); // 'Autonomous (RL)' or 'Manual Overrides'
  const wsRef = useRef(null);

  // Connect to backend WebSocket
  useEffect(() => {
    const connectWS = () => {
      const ws = new WebSocket('ws://127.0.0.1:8000/ws/sim');
      wsRef.current = ws;

      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          setWsData(payload);
        } catch (e) {
          console.error("Failed to parse WebSocket JSON payload:", e);
        }
      };

      ws.onclose = () => {
        console.log("WebSocket closed. Attempting reconnection...");
        setTimeout(connectWS, 2000);
      };

      ws.onerror = (err) => {
        console.error("WebSocket encountered an error:", err);
      };
    };

    connectWS();
    return () => {
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  // Keyboard Event Handlers for Ego Manual Overrides
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (controlMode !== 'Manual Overrides' || !wsRef.current) return;
      
      let val = null;
      if (e.key === 'ArrowUp' || e.key === 'w') val = 'accelerate';
      else if (e.key === 'ArrowDown' || e.key === 's') val = 'brake';
      else if (e.key === 'ArrowLeft' || e.key === 'a') val = 'left';
      else if (e.key === 'ArrowRight' || e.key === 'd') val = 'right';

      if (val) {
        e.preventDefault();
        wsRef.current.send(JSON.stringify({ action: 'manual_control', value: val }));
      }
    };

    const handleKeyUp = (e) => {
      if (controlMode !== 'Manual Overrides' || !wsRef.current) return;
      if (['ArrowUp', 'w', 'ArrowDown', 's'].includes(e.key)) {
        wsRef.current.send(JSON.stringify({ action: 'manual_control', value: 'maintain' }));
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('keyup', handleKeyUp);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('keyup', handleKeyUp);
    };
  }, [controlMode]);

  // Actions
  const handleSpawnAmbulance = async () => {
    try {
      await fetch('http://127.0.0.1:8000/api/spawn-ambulance', { method: 'POST' });
    } catch (e) {
      console.error(e);
    }
  };

  const handleSpawnPedestrian = async () => {
    try {
      await fetch('http://127.0.0.1:8000/api/spawn-pedestrian', { method: 'POST' });
    } catch (e) {
      console.error(e);
    }
  };

  const handleWeatherChange = async (weatherVal) => {
    try {
      await fetch('http://127.0.0.1:8000/api/weather', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ weather: weatherVal })
      });
    } catch (e) {
      console.error(e);
    }
  };

  const handleResetSim = async () => {
    try {
      await fetch('http://127.0.0.1:8000/api/reset', { method: 'POST' });
    } catch (e) {
      console.error(e);
    }
  };

  const handleTriggerScenarioLocal = (scenario) => {
    // LLM generated callback
    console.log("Injected LLM scenario:", scenario);
  };

  // Inspect Selected Vehicle
  const selectedVehicle = wsData.vehicles.find(v => v.id === selectedVehicleId);
  const selectedAlert = selectedVehicleId ? wsData.alerts[selectedVehicleId] : null;

  return (
    <div className="min-h-screen text-slate-100 flex flex-col font-sans select-none pb-8">
      {/* 1. Header Navigation Bar */}
      <header className="glass-panel border-b border-slate-800/80 px-6 py-4 flex items-center justify-between sticky top-0 z-50">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-blue-600/10 rounded-xl border border-blue-500/20">
            <Shield className="w-6 h-6 text-blue-500 fill-current" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight font-outfit text-white flex items-center gap-2">
              NeuroDrive
              <span className="text-[10px] bg-blue-500/10 border border-blue-500/30 text-blue-400 font-semibold px-2 py-0.5 rounded-full uppercase tracking-wider">
                Cognitive Mobility Brain
              </span>
            </h1>
            <p className="text-[10px] text-slate-400">Autonomous Vehicle Decision & Edge-Case Training Hub</p>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <button 
            onClick={handleSpawnAmbulance}
            className="px-4 py-2 bg-red-950/60 border border-red-800 text-red-400 hover:bg-red-900 hover:text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all duration-300 shadow-lg shadow-red-950/20"
          >
            <HeartPulse className="w-4 h-4" />
            Spawn Ambulance (Green Corridor)
          </button>
          <button 
            onClick={handleSpawnPedestrian}
            className="px-4 py-2 bg-slate-900 border border-slate-800 hover:bg-slate-800 text-slate-200 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all duration-300"
          >
            Spawn Pedestrian
          </button>
          <button 
            onClick={handleResetSim}
            className="p-2 bg-slate-900 border border-slate-800 hover:bg-slate-800 rounded-lg text-slate-300 transition-colors"
            title="Reset Simulation"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </header>

      <main className="flex-1 max-w-[1600px] w-full mx-auto px-6 pt-6 flex flex-col">
        {/* 2. Top Analytical Summary Widgets */}
        <MetricsGrid metrics={wsData.metrics} weather={wsData.weather} />

        {/* 3. Main Sandbox Workspace */}
        <div className="flex-1 grid grid-cols-1 lg:grid-cols-4 gap-6 min-h-0">
          
          {/* Simulation Viewer (Cols 1-3) */}
          <div className="lg:col-span-3 flex flex-col min-h-0 h-[500px] lg:h-[620px]">
            <LiveSimCanvas 
              vehicles={wsData.vehicles}
              pedestrians={wsData.pedestrians}
              lights={wsData.lights}
              alerts={wsData.alerts}
              weather={wsData.weather}
              onSelectVehicle={setSelectedVehicleId}
              selectedVehicleId={selectedVehicleId}
            />
          </div>

          {/* Right Sidebar Inspector (Col 4) */}
          <div className="lg:col-span-1 flex flex-col gap-5">
            {/* Control Panel / Weather Overrides */}
            <div className="glass-panel rounded-xl border border-slate-800 p-5">
              <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">Weather Simulator</h3>
              <div className="grid grid-cols-3 gap-2">
                {['clear', 'rain', 'fog'].map((w) => (
                  <button
                    key={w}
                    onClick={() => handleWeatherChange(w)}
                    className={`py-2 text-xs font-medium rounded-lg border transition-all capitalize ${
                      wsData.weather === w
                        ? 'bg-blue-600/10 border-blue-500/50 text-blue-400'
                        : 'bg-slate-950 border-slate-900 text-slate-400 hover:bg-slate-900 hover:border-slate-800'
                    }`}
                  >
                    {w}
                  </button>
                ))}
              </div>
            </div>

            {/* Vehicle Inspector Card */}
            <div className="glass-panel rounded-xl border border-slate-800 p-5 flex-1 flex flex-col justify-between">
              <div>
                <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-4 flex items-center gap-1.5 border-b border-slate-900 pb-2">
                  <Info className="w-3.5 h-3.5 text-blue-500" />
                  Agent Inspector
                </h3>

                {selectedVehicle ? (
                  <div className="space-y-4">
                    <div className="flex justify-between items-center bg-slate-950 p-2.5 rounded border border-slate-900">
                      <span className="text-xs font-bold text-white uppercase tracking-wider font-outfit">{selectedVehicle.id}</span>
                      <span className={`text-[10px] px-2 py-0.5 rounded font-semibold uppercase ${
                        selectedVehicle.type === 'ambulance' ? 'bg-red-500/10 text-red-400 border border-red-500/20' :
                        selectedVehicle.type === 'autonomous' ? 'bg-blue-500/10 text-blue-400 border border-blue-500/20' :
                        'bg-slate-900 text-slate-400 border border-slate-800'
                      }`}>
                        {selectedVehicle.type}
                      </span>
                    </div>

                    <div className="grid grid-cols-2 gap-3 text-xs">
                      <div className="bg-slate-950/60 p-2 rounded border border-slate-900">
                        <div className="text-[10px] text-slate-500 font-semibold mb-0.5">Speed</div>
                        <div className="font-semibold text-slate-200">{Math.round(selectedVehicle.speed * 3.6)} km/h</div>
                      </div>
                      <div className="bg-slate-950/60 p-2 rounded border border-slate-900">
                        <div className="text-[10px] text-slate-500 font-semibold mb-0.5">Lane Position</div>
                        <div className="font-semibold text-slate-200">{selectedVehicle.lane === 0 ? 'Left (Fast)' : 'Right (Slow)'}</div>
                      </div>
                      <div className="bg-slate-950/60 p-2 rounded border border-slate-900">
                        <div className="text-[10px] text-slate-500 font-semibold mb-0.5">State</div>
                        <div className={`font-semibold capitalize ${
                          selectedVehicle.state === 'collision' ? 'text-red-500' :
                          selectedVehicle.state === 'braking' ? 'text-amber-500' :
                          'text-green-500'
                        }`}>{selectedVehicle.state}</div>
                      </div>
                      <div className="bg-slate-950/60 p-2 rounded border border-slate-900">
                        <div className="text-[10px] text-slate-500 font-semibold mb-0.5">Risk Rating</div>
                        <div className={`font-semibold ${
                          selectedVehicle.risk > 70 ? 'text-red-500' :
                          selectedVehicle.risk > 30 ? 'text-amber-500' : 'text-slate-400'
                        }`}>{selectedVehicle.risk}%</div>
                      </div>
                    </div>

                    {/* Bounding box collision risk warnings */}
                    {selectedAlert && (
                      <div className="bg-red-950/40 border border-red-800/60 rounded-lg p-3 text-xs space-y-1.5 slide-in">
                        <div className="font-semibold text-red-400 flex items-center gap-1">
                          <CloudLightning className="w-3.5 h-3.5" />
                          Risk Assessment Alert!
                        </div>
                        <div className="text-slate-300">Potential crash predicted in <strong className="text-white">{selectedAlert.ttc}s</strong>.</div>
                        <div className="text-[10px] text-slate-400">Target Action: <span className="text-amber-400 font-semibold uppercase">{selectedAlert.target_action}</span></div>
                      </div>
                    )}

                    {/* Show control mode toggler only for Autonomous/Ego vehicle */}
                    {selectedVehicle.id === 'ego_agent' && (
                      <div className="border-t border-slate-900 pt-3.5 mt-2 space-y-3">
                        <h4 className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">Ego Decision overrides</h4>
                        <div className="flex bg-slate-950 border border-slate-900 rounded-lg p-1">
                          {['Autonomous (RL)', 'Manual Overrides'].map((mode) => (
                            <button
                              key={mode}
                              onClick={() => setControlMode(mode)}
                              className={`flex-1 py-1 text-xs font-medium rounded transition-all ${
                                controlMode === mode
                                  ? 'bg-blue-600 text-white shadow'
                                  : 'text-slate-400 hover:text-slate-200'
                              }`}
                            >
                              {mode === 'Autonomous (RL)' ? 'RL Brain' : 'WASD Drive'}
                            </button>
                          ))}
                        </div>
                        {controlMode === 'Manual Overrides' && (
                          <div className="bg-blue-950/30 border border-blue-900/50 p-3 rounded-lg text-[10px] text-blue-300 leading-normal flex items-start gap-2">
                            <Navigation className="w-4 h-4 shrink-0 text-blue-400 rotate-45" />
                            <div>
                              Focus manual overrides: use the <strong className="text-white">W/A/S/D</strong> keys or arrow keys on your keyboard to steer the agent dynamically.
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="text-xs text-slate-500 italic py-8 text-center flex flex-col items-center justify-center gap-2">
                    <Info className="w-6 h-6 text-slate-700" />
                    Select a vehicle on the interactive map canvas to inspect real-time sensor metrics and AI action recommendations.
                  </div>
                )}
              </div>
              
              {/* Bottom legend panel */}
              <div className="border-t border-slate-900 pt-4 mt-4 text-[10px] text-slate-500 space-y-1">
                <div className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#E74C3C]" /> Ambulance (Emergency)</div>
                <div className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#3498DB]" /> Ego/RL Controlled Vehicle</div>
                <div className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-slate-600" /> Background Simulation Agent</div>
              </div>
            </div>
          </div>
        </div>

        {/* 4. Bottom Controls: Scenario generator (left) + Reinforcement learning (right) */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-6">
          <LLMConsole onTriggerScenario={handleTriggerScenarioLocal} />
          <RLControls onResetSim={handleResetSim} />
        </div>
      </main>
    </div>
  );
}
