import React from 'react';
import { ShieldCheck, HeartPulse, Sparkles, AlertCircle, CloudSun, Users } from 'lucide-react';

export default function MetricsGrid({ metrics, weather }) {
  const survivalRate = metrics?.safety_score ?? 100.0;
  const collisionsAvoided = metrics?.collisions_avoided ?? 0;
  const emergencyTrips = metrics?.emergency_trips ?? 0;
  const activeVehicles = metrics?.active_vehicles ?? 0;
  const difficulty = metrics?.difficulty ?? 3;

  // Compute survival rate colors
  const getSurvivalColor = (score) => {
    if (score >= 85) return 'text-green-500';
    if (score >= 65) return 'text-amber-500';
    return 'text-red-500';
  };

  // Compute difficulty colors
  const getDifficultyColor = (level) => {
    if (level >= 8) return 'text-red-400';
    if (level >= 5) return 'text-amber-400';
    return 'text-blue-400';
  };

  return (
    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4 mb-6">
      {/* 1. Survival Rate */}
      <div className="glass-panel glass-panel-hover rounded-xl border border-slate-800 p-4 transition-all duration-300 flex items-center gap-3">
        <div className="p-2.5 bg-green-500/10 rounded-lg border border-green-500/20">
          <ShieldCheck className="w-5 h-5 text-green-500" />
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-500 font-bold font-outfit">Survival Rate</div>
          <div className={`text-xl font-bold tracking-tight ${getSurvivalColor(survivalRate)}`}>
            {survivalRate}%
          </div>
        </div>
      </div>

      {/* 2. Collisions Avoided */}
      <div className="glass-panel glass-panel-hover rounded-xl border border-slate-800 p-4 transition-all duration-300 flex items-center gap-3">
        <div className="p-2.5 bg-blue-500/10 rounded-lg border border-blue-500/20">
          <AlertCircle className="w-5 h-5 text-blue-500" />
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-500 font-bold font-outfit">Collisions Avoided</div>
          <div className="text-xl font-bold text-slate-100 tracking-tight">
            {collisionsAvoided}
          </div>
        </div>
      </div>

      {/* 3. Emergency Trips Completed */}
      <div className="glass-panel glass-panel-hover rounded-xl border border-slate-800 p-4 transition-all duration-300 flex items-center gap-3">
        <div className="p-2.5 bg-red-500/10 rounded-lg border border-red-500/20">
          <HeartPulse className="w-5 h-5 text-red-500" />
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-500 font-bold font-outfit">Green Corridors</div>
          <div className="text-xl font-bold text-slate-100 tracking-tight">
            {emergencyTrips} Done
          </div>
        </div>
      </div>

      {/* 4. Active Vehicles */}
      <div className="glass-panel glass-panel-hover rounded-xl border border-slate-800 p-4 transition-all duration-300 flex items-center gap-3">
        <div className="p-2.5 bg-purple-500/10 rounded-lg border border-purple-500/20">
          <Users className="w-5 h-5 text-purple-500" />
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-500 font-bold font-outfit">Sim Agents</div>
          <div className="text-xl font-bold text-slate-100 tracking-tight">
            {activeVehicles} Cars
          </div>
        </div>
      </div>

      {/* 5. Dynamic AI Difficulty */}
      <div className="glass-panel glass-panel-hover rounded-xl border border-slate-800 p-4 transition-all duration-300 flex items-center gap-3">
        <div className="p-2.5 bg-amber-500/10 rounded-lg border border-amber-500/20">
          <Sparkles className="w-5 h-5 text-amber-400" />
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-500 font-bold font-outfit">AI Difficulty</div>
          <div className={`text-xl font-bold tracking-tight ${getDifficultyColor(difficulty)}`}>
            Level {difficulty}/10
          </div>
        </div>
      </div>

      {/* 6. Active Weather */}
      <div className="glass-panel glass-panel-hover rounded-xl border border-slate-800 p-4 transition-all duration-300 flex items-center gap-3">
        <div className="p-2.5 bg-indigo-500/10 rounded-lg border border-indigo-500/20">
          <CloudSun className="w-5 h-5 text-indigo-500" />
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-500 font-bold font-outfit">Weather</div>
          <div className="text-xl font-bold text-slate-100 capitalize tracking-tight">
            {weather}
          </div>
        </div>
      </div>
    </div>
  );
}
