import React, { useState } from 'react';
import { Play, Terminal, Cpu, AlertTriangle, Cloud, ShieldAlert } from 'lucide-react';

export default function LLMConsole({ onTriggerScenario }) {
  const [model, setModel] = useState('deepseek-r1:8b');
  const [prompt, setPrompt] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [logs, setLogs] = useState([
    { time: '00:00:00', type: 'system', msg: 'NeuroDrive Ollama Console Initialized.' },
    { time: '00:00:00', type: 'system', msg: 'Recommended Models: DeepSeek-R1, Llama3, Qwen.' }
  ]);
  const [activeScenario, setActiveScenario] = useState(null);

  const triggerGeneration = async () => {
    setIsLoading(true);
    const timestamp = new Date().toLocaleTimeString();
    
    // Add request log
    setLogs((prev) => [
      ...prev,
      { time: timestamp, type: 'info', msg: `Querying local Ollama API (${model})...` },
      { time: timestamp, type: 'prompt', msg: prompt || 'Generate default random traffic edge case...' }
    ]);

    try {
      const res = await fetch('http://127.0.0.1:8000/api/generate-scenario', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: prompt || null,
          model: model
        })
      });

      if (res.ok) {
        const data = await res.json();
        const doneTime = new Date().toLocaleTimeString();
        
        // Add success logs
        setLogs((prev) => [
          ...prev,
          { time: doneTime, type: 'success', msg: 'LLM generated scenario payload successfully.' },
          { time: doneTime, type: 'json', msg: JSON.stringify(data.scenario, null, 2) }
        ]);

        setActiveScenario(data.scenario);
        // Propagate changes to parent/sim state
        onTriggerScenario(data.scenario);
      } else {
        throw new Error(`Server returned code ${res.status}`);
      }
    } catch (e) {
      const errTime = new Date().toLocaleTimeString();
      setLogs((prev) => [
        ...prev,
        { time: errTime, type: 'error', msg: `Ollama connection failed: ${e.message}. Active fallback scenario.` }
      ]);
      
      // Load fallback scenario locally to keep the app working
      const fallbacks = [
        { weather: 'fog', traffic: 'high', hazard: 'pedestrian crossing', difficulty: 8, description: 'Fog with pedestrian crossing' },
        { weather: 'rain', traffic: 'medium', hazard: 'roadblock', difficulty: 7, description: 'Rain with construction roadblock' },
        { weather: 'clear', traffic: 'high', hazard: 'ambulance approaching', difficulty: 6, description: 'Ambulance green corridor clearance' }
      ];
      const fallback = fallbacks[Math.floor(Math.random() * fallbacks.length)];
      setActiveScenario(fallback);
      onTriggerScenario(fallback);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="glass-panel rounded-xl border border-slate-800 p-5 flex flex-col h-[400px] slide-in">
      <div className="flex justify-between items-center mb-4">
        <h3 className="text-sm font-semibold tracking-wider text-slate-300 uppercase flex items-center gap-2">
          <Cpu className="w-4 h-4 text-blue-500" />
          LLM Edge-Case Scenario Generator
        </h3>
        <select
          value={model}
          onChange={(e) => setModel(e.target.value)}
          className="bg-slate-900 border border-slate-800 text-xs text-slate-300 rounded px-2 py-1 focus:outline-none focus:border-blue-500"
        >
          <option value="deepseek-r1:8b">DeepSeek-R1 (8B)</option>
          <option value="llama3:8b">Llama 3 (8B)</option>
          <option value="qwen:7b">Qwen (7B)</option>
        </select>
      </div>

      {/* Input area */}
      <div className="flex gap-2 mb-4">
        <input
          type="text"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          disabled={isLoading}
          placeholder="Describe an edge case (e.g. 'heavy rain with sensor blackout')..."
          className="flex-1 bg-slate-950 border border-slate-800 rounded px-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-all"
        />
        <button
          onClick={triggerGeneration}
          disabled={isLoading}
          className="px-4 py-1.5 bg-blue-600 hover:bg-blue-500 disabled:bg-blue-800 text-white font-medium text-xs rounded transition-all flex items-center gap-1.5"
        >
          <Play className="w-3.5 h-3.5 fill-current" />
          {isLoading ? 'Generating...' : 'Trigger'}
        </button>
      </div>

      {/* Grid Layout: Active scenario + Logs console */}
      <div className="flex-1 grid grid-cols-3 gap-4 min-h-0">
        {/* Left Column: Active Scenario Display */}
        <div className="bg-slate-950 border border-slate-900 rounded-lg p-3.5 flex flex-col justify-between overflow-y-auto">
          <div>
            <h4 className="text-xs font-semibold text-slate-400 mb-2 uppercase tracking-wide">Active Scenario</h4>
            {activeScenario ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2">
                  <Cloud className="w-3.5 h-3.5 text-slate-400" />
                  <span className="text-xs text-slate-300 capitalize">Weather: {activeScenario.weather}</span>
                </div>
                <div className="flex items-center gap-2">
                  <ShieldAlert className="w-3.5 h-3.5 text-slate-400" />
                  <span className="text-xs text-slate-300 capitalize">Hazard: {activeScenario.hazard}</span>
                </div>
                <div className="flex items-center gap-2">
                  <AlertTriangle className="w-3.5 h-3.5 text-slate-400" />
                  <span className="text-xs text-slate-300">Difficulty: {activeScenario.difficulty}/10</span>
                </div>
                <p className="text-xs text-slate-400 italic mt-1 leading-relaxed border-t border-slate-900 pt-2">
                  {activeScenario.description || 'No description provided.'}
                </p>
              </div>
            ) : (
              <div className="text-xs text-slate-600 italic py-4">No active AI scenario. Trigger one above.</div>
            )}
          </div>
          {activeScenario && (
            <div className="text-[10px] text-slate-500 border-t border-slate-900 pt-2">
              Status: Injected & Simulating
            </div>
          )}
        </div>

        {/* Right Columns: Console Log */}
        <div className="col-span-2 bg-slate-950 border border-slate-900 rounded-lg p-3 flex flex-col min-h-0 font-mono">
          <div className="flex items-center gap-1.5 text-xs text-slate-400 mb-2 border-b border-slate-900 pb-1.5">
            <Terminal className="w-3.5 h-3.5" />
            <span>AI Brain Terminal Output</span>
          </div>
          <div className="flex-1 overflow-y-auto space-y-1.5 pr-1 text-[11px]">
            {logs.map((log, idx) => (
              <div key={idx} className="leading-5">
                <span className="text-slate-600 mr-2">[{log.time}]</span>
                {log.type === 'error' && <span className="text-red-400">{log.msg}</span>}
                {log.type === 'success' && <span className="text-green-400">{log.msg}</span>}
                {log.type === 'info' && <span className="text-blue-400">{log.msg}</span>}
                {log.type === 'prompt' && <span className="text-slate-400">Prompt &gt; {log.msg}</span>}
                {log.type === 'json' && (
                  <pre className="bg-slate-900/60 p-2 rounded text-[10px] text-slate-300 mt-1 whitespace-pre-wrap">
                    {log.msg}
                  </pre>
                )}
                {log.type === 'system' && <span className="text-purple-400">{log.msg}</span>}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
