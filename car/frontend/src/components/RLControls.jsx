import React, { useState, useEffect } from 'react';
import { Play, Square, TrendingUp, Sliders, RefreshCw, BarChart2, ShieldCheck, Zap } from 'lucide-react';
import { Line } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
} from 'chart.js';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

export default function RLControls({ onResetSim }) {
  const [sessionActive, setSessionActive] = useState(false);
  const [sessionTimeLeft, setSessionTimeLeft] = useState(900);
  const [allAgentsRl, setAllAgentsRl] = useState(false);
  const [sessionDuration, setSessionDuration] = useState(15); // minutes
  const [isTraining, setIsTraining] = useState(false);
  const [metricsHistory, setMetricsHistory] = useState([]);
  const [refreshTrigger, setRefreshTrigger] = useState(0);

  // Poll session status every 1 second
  useEffect(() => {
    const fetchSessionStatus = async () => {
      try {
        const res = await fetch('http://127.0.0.1:8000/api/session/status');
        if (res.ok) {
          const data = await res.json();
          setSessionActive(data.is_active);
          setSessionTimeLeft(data.time_left);
          setAllAgentsRl(data.all_agents_rl);
          setIsTraining(data.is_training);
        }
      } catch (err) {
        console.error('Error fetching session status:', err);
      }
    };

    fetchSessionStatus();
    const interval = setInterval(fetchSessionStatus, 1000);
    return () => clearInterval(interval);
  }, []);

  // Load metrics history
  useEffect(() => {
    const fetchMetrics = async () => {
      try {
        const res = await fetch('http://127.0.0.1:8000/api/metrics');
        if (res.ok) {
          const data = await res.json();
          setMetricsHistory(data.reverse());
        }
      } catch (err) {
        console.error('Error fetching metrics:', err);
      }
    };
    fetchMetrics();
    const interval = setInterval(fetchMetrics, 5000);
    return () => clearInterval(interval);
  }, [refreshTrigger]);

  const handleStartSession = async () => {
    try {
      const res = await fetch('http://127.0.0.1:8000/api/session/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ duration_minutes: parseFloat(sessionDuration) })
      });
      if (res.ok) {
        setSessionActive(true);
      }
    } catch (err) {
      console.error('Error starting session:', err);
    }
  };

  const handleStopSession = async () => {
    try {
      await fetch('http://127.0.0.1:8000/api/session/stop', { method: 'POST' });
      setSessionActive(false);
    } catch (err) {
      console.error('Error stopping session:', err);
    }
  };

  const handleToggleAllAgentsRL = async (val) => {
    try {
      const res = await fetch('http://127.0.0.1:8000/api/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ all_agents_rl: val })
      });
      if (res.ok) {
        setAllAgentsRl(val);
      }
    } catch (err) {
      console.error('Error toggling AI driving:', err);
    }
  };

  const formatTime = (secs) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  };

  // Setup Chart Data
  const chartData = {
    labels: metricsHistory.map((_, i) => `T-${metricsHistory.length - 1 - i}`),
    datasets: [
      {
        label: 'Survival Rate %',
        data: metricsHistory.map(m => m.safety_score),
        borderColor: '#10b981', // emerald green
        backgroundColor: 'rgba(16, 185, 129, 0.05)',
        tension: 0.3,
        fill: true,
        yAxisID: 'y'
      },
      {
        label: 'Collisions Avoided',
        data: metricsHistory.map(m => m.collisions_avoided),
        borderColor: '#3b82f6', // blue
        backgroundColor: 'rgba(59, 130, 246, 0.05)',
        tension: 0.3,
        fill: true,
        yAxisID: 'y1'
      }
    ]
  };

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        display: true,
        position: 'top',
        labels: {
          color: '#94a3b8',
          font: { size: 10, family: 'Inter' }
        }
      },
      tooltip: {
        mode: 'index',
        intersect: false
      }
    },
    scales: {
      x: {
        grid: { display: false },
        ticks: { color: '#64748b', font: { size: 9 } }
      },
      y: {
        type: 'linear',
        display: true,
        position: 'left',
        min: 0,
        max: 100,
        grid: { color: 'rgba(255,255,255,0.03)' },
        ticks: { color: '#10b981', font: { size: 9 } }
      },
      y1: {
        type: 'linear',
        display: true,
        position: 'right',
        grid: { drawOnChartArea: false },
        ticks: { color: '#3b82f6', font: { size: 9 } }
      }
    }
  };

  return (
    <div className="glass-panel rounded-xl border border-slate-800 p-5 flex flex-col h-[400px] slide-in">
      <h3 className="text-sm font-semibold tracking-wider text-slate-300 uppercase flex items-center justify-between mb-4 border-b border-slate-900 pb-2">
        <span className="flex items-center gap-2">
          <Sliders className="w-4 h-4 text-emerald-500" />
          Continuous Simulation & Learning Sessions
        </span>
        <button 
          onClick={() => setRefreshTrigger(prev => prev + 1)}
          className="text-slate-500 hover:text-slate-300 transition-colors p-1"
        >
          <RefreshCw className="w-3.5 h-3.5" />
        </button>
      </h3>

      <div className="flex-1 grid grid-cols-1 md:grid-cols-3 gap-4 min-h-0">
        {/* Left Column: Session and Agent Controls */}
        <div className="bg-slate-950 border border-slate-900 rounded-lg p-3.5 flex flex-col justify-between">
          <div className="space-y-4">
            {/* 1. Timed Session Settings */}
            <div>
              <label className="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-2">
                Session Settings
              </label>
              
              {sessionActive ? (
                <div className="bg-emerald-950/30 border border-emerald-800/40 p-3 rounded-lg flex flex-col items-center justify-center">
                  <div className="text-[10px] text-emerald-400 uppercase font-semibold tracking-widest pulse-subtle flex items-center gap-1 mb-1">
                    <Zap className="w-3 h-3 fill-current" />
                    Session Active
                  </div>
                  <div className="text-2xl font-bold font-mono text-white tracking-tight">
                    {formatTime(sessionTimeLeft)}
                  </div>
                </div>
              ) : (
                <div className="flex items-center gap-2">
                  <select
                    value={sessionDuration}
                    onChange={(e) => setSessionDuration(e.target.value)}
                    className="bg-slate-900 border border-slate-800 rounded px-2.5 py-1.5 text-xs text-slate-300 font-semibold focus:outline-none focus:border-blue-500/50 flex-1"
                  >
                    <option value="1">1 Minute Test</option>
                    <option value="5">5 Minutes</option>
                    <option value="15">15 Minutes</option>
                    <option value="30">30 Minutes</option>
                  </select>
                </div>
              )}
            </div>

            {/* 2. Toggle AI control on all vehicles */}
            <div className="border-t border-slate-900 pt-3">
              <label className="flex items-center justify-between cursor-pointer">
                <div>
                  <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">
                    AI Driving (35+ Cars)
                  </div>
                  <div className="text-[9px] text-slate-500 mt-0.5">
                    Drive all vehicles via policy
                  </div>
                </div>
                <input
                  type="checkbox"
                  checked={allAgentsRl}
                  onChange={(e) => handleToggleAllAgentsRL(e.target.checked)}
                  className="sr-only peer"
                />
                <div className="relative w-9 h-5 bg-slate-800 rounded-full peer peer-focus:ring-2 peer-focus:ring-blue-800/50 peer-checked:after:translate-x-full rtl:peer-checked:after:-translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-0.5 after:start-[2px] after:bg-slate-400 after:border-slate-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-blue-600 peer-checked:after:bg-white"></div>
              </label>
            </div>
          </div>

          {/* Action buttons */}
          <div className="space-y-2 pt-4 border-t border-slate-900">
            {sessionActive ? (
              <button
                onClick={handleStopSession}
                className="w-full py-2 bg-red-600 hover:bg-red-500 text-white font-semibold text-xs rounded transition-all flex items-center justify-center gap-1.5 shadow shadow-red-900/20"
              >
                <Square className="w-3.5 h-3.5 fill-current" />
                Stop Session & Save
              </button>
            ) : (
              <button
                onClick={handleStartSession}
                className="w-full py-2 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs rounded transition-all flex items-center justify-center gap-1.5 shadow shadow-emerald-950/20"
              >
                <Play className="w-3.5 h-3.5 fill-current" />
                Start timed session
              </button>
            )}
            
            <button
              onClick={onResetSim}
              className="w-full py-2 bg-slate-900 hover:bg-slate-800 text-slate-400 border border-slate-800 hover:text-slate-200 font-medium text-xs rounded transition-all flex items-center justify-center gap-1.5"
            >
              Reset Simulation
            </button>
          </div>
        </div>

        {/* Right Columns: Chart.js visualization */}
        <div className="md:col-span-2 bg-slate-950 border border-slate-900 rounded-lg p-3.5 flex flex-col min-h-0">
          <div className="flex items-center gap-1.5 text-xs text-slate-400 mb-2">
            <TrendingUp className="w-4 h-4 text-emerald-500" />
            <span>Continuous Learning Metrics (Survival & Mitigation History)</span>
          </div>
          <div className="flex-1 relative min-h-0">
            {metricsHistory.length > 1 ? (
              <Line data={chartData} options={chartOptions} />
            ) : (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-slate-700">
                <BarChart2 className="w-8 h-8" />
                <span className="text-xs italic">Waiting for simulation telemetry logs...</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
