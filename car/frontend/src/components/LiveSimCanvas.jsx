import React, { useRef, useEffect, useState } from 'react';

export default function LiveSimCanvas({ vehicles, pedestrians, lights, alerts, weather, onSelectVehicle, selectedVehicleId }) {
  const canvasRef = useRef(null);
  const [zoom, setZoom] = useState(1.0);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const [flashTimer, setFlashTimer] = useState(0);

  // Periodic timer for ambulance flashing lights
  useEffect(() => {
    const timer = setInterval(() => {
      setFlashTimer((prev) => (prev + 1) % 2);
    }, 200);
    return () => clearInterval(timer);
  }, []);

  // Drawing Loop
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    
    // Clear Canvas
    ctx.fillStyle = '#0c0f12'; // Slate dark background
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    
    ctx.save();
    // Apply pan and zoom
    ctx.translate(pan.x, pan.y);
    ctx.scale(zoom, zoom);

    // 1. Draw Grass/Base Field
    ctx.fillStyle = '#1b231a'; // Natural dark green grass
    ctx.fillRect(0, 0, 1000, 800);

    // 2. Draw Road Network
    drawRoads(ctx);
    
    // 3. Draw Crosswalks at Junctions
    drawCrosswalks(ctx);

    // 4. Draw Traffic Lights (Junction states)
    drawTrafficSignals(ctx, lights);

    // 5. Draw Pedestrians
    drawPedestrians(ctx, pedestrians);

    // 6. Draw Vehicles
    drawVehicles(ctx, vehicles, alerts, selectedVehicleId, flashTimer);

    // 7. Draw Weather Effects
    drawWeather(ctx, weather, canvas.width, canvas.height);

    ctx.restore();
  }, [vehicles, pedestrians, lights, alerts, weather, zoom, pan, selectedVehicleId, flashTimer]);

  // Helper: Draw Road Segments (asphalt, lanes, dividers)
  const drawRoads = (ctx) => {
    // Road centerlines in grid
    const cols = [150, 500, 850];
    const rows = [150, 400, 650];
    const roadWidth = 48; // Total width for 4 lanes (2 directions * 2 lanes * 12px)

    ctx.fillStyle = '#1e1e1e'; // Dark asphalt gray

    // Draw vertical roads
    cols.forEach(x => {
      ctx.fillRect(x - roadWidth/2, 0, roadWidth, 800);
    });

    // Draw horizontal roads
    rows.forEach(y => {
      ctx.fillRect(0, y - roadWidth/2, 1000, roadWidth);
    });

    // Draw Road markings (Center yellow line and dashed lane lines)
    ctx.lineWidth = 1.5;
    
    // Vertical road markings
    cols.forEach(x => {
      // Yellow double center line
      ctx.strokeStyle = '#eab308'; // Amber yellow
      ctx.setLineDash([]);
      ctx.beginPath();
      ctx.moveTo(x - 1, 0); ctx.lineTo(x - 1, 800);
      ctx.moveTo(x + 1, 0); ctx.lineTo(x + 1, 800);
      ctx.stroke();

      // Dashed lane separators (White)
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.4)';
      ctx.setLineDash([8, 8]);
      ctx.beginPath();
      // Lane 0/1 separators (Left side of center and Right side)
      ctx.moveTo(x - 12, 0); ctx.lineTo(x - 12, 800);
      ctx.moveTo(x + 12, 0); ctx.lineTo(x + 12, 800);
      ctx.stroke();
    });

    // Horizontal road markings
    rows.forEach(y => {
      // Yellow double centerline
      ctx.strokeStyle = '#eab308';
      ctx.setLineDash([]);
      ctx.beginPath();
      ctx.moveTo(0, y - 1); ctx.lineTo(1000, y - 1);
      ctx.moveTo(0, y + 1); ctx.lineTo(1000, y + 1);
      ctx.stroke();

      // Dashed lane separators
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.4)';
      ctx.setLineDash([8, 8]);
      ctx.beginPath();
      ctx.moveTo(0, y - 12); ctx.lineTo(1000, y - 12);
      ctx.moveTo(0, y + 12); ctx.lineTo(1000, y + 12);
      ctx.stroke();
    });
  };

  const drawCrosswalks = (ctx) => {
    const cols = [150, 500, 850];
    const rows = [150, 400, 650];
    
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.5)';
    ctx.lineWidth = 3;
    ctx.setLineDash([4, 4]);

    cols.forEach(x => {
      rows.forEach(y => {
        // Draw crosswalk lines around junctions (at offset 35px)
        // North crosswalk
        ctx.beginPath(); ctx.moveTo(x - 20, y - 35); ctx.lineTo(x + 20, y - 35); ctx.stroke();
        // South crosswalk
        ctx.beginPath(); ctx.moveTo(x - 20, y + 35); ctx.lineTo(x + 20, y + 35); ctx.stroke();
        // West crosswalk
        ctx.beginPath(); ctx.moveTo(x - 35, y - 20); ctx.lineTo(x - 35, y + 20); ctx.stroke();
        // East crosswalk
        ctx.beginPath(); ctx.moveTo(x + 35, y - 20); ctx.lineTo(x + 35, y + 20); ctx.stroke();
      });
    });
    ctx.setLineDash([]); // Reset
  };

  const drawTrafficSignals = (ctx, lights) => {
    if (!lights) return;
    
    lights.forEach(j => {
      // Signals are grouped in 'signals' object containing edge_id -> status ('red', 'yellow', 'green')
      // Let's draw small signal circles relative to junction center (j.x, j.y)
      const offset = 28;
      
      Object.entries(j.signals || {}).forEach(([edgeId, status]) => {
        // Determine position based on incoming direction
        let sx = j.x;
        let sy = j.y;
        
        if (edgeId.includes("_to_")) {
          const fromNode = edgeId.split("_to_")[0];
          // Simple heuristic to place signals
          const nodeCoord = fromNode.startsWith("J_") || fromNode.startsWith("B_");
          if (fromNode.includes("N") || (fromNode.startsWith("J_") && fromNode[2] < j.id[2])) {
            // Comes from North (drawing at North entrance of junction)
            sx = j.x - 14;
            sy = j.y - offset;
          } else if (fromNode.includes("S") || (fromNode.startsWith("J_") && fromNode[2] > j.id[2])) {
            // Comes from South
            sx = j.x + 14;
            sy = j.y + offset;
          } else if (fromNode.includes("W") || (fromNode.startsWith("J_") && fromNode[4] < j.id[4])) {
            // Comes from West
            sx = j.x - offset;
            sy = j.y + 14;
          } else {
            // Comes from East
            sx = j.x + offset;
            sy = j.y - 14;
          }
        }

        // Draw outer ring
        ctx.fillStyle = '#111827';
        ctx.beginPath();
        ctx.arc(sx, sy, 5, 0, Math.PI * 2);
        ctx.fill();

        // Draw light
        let color = '#ef4444'; // Red
        if (status === 'green') color = '#10b981';
        else if (status === 'yellow') color = '#f59e0b';
        
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(sx, sy, 3.5, 0, Math.PI * 2);
        ctx.fill();
      });
    });
  };

  const drawPedestrians = (ctx, pedestrians) => {
    if (!pedestrians) return;
    
    pedestrians.forEach(p => {
      ctx.fillStyle = '#f59e0b'; // Amber pedestrian shirt
      ctx.beginPath();
      ctx.arc(p.x, p.y, 4, 0, Math.PI * 2);
      ctx.fill();
      
      // Draw head
      ctx.fillStyle = '#ffedd5';
      ctx.beginPath();
      ctx.arc(p.x, p.y, 2, 0, Math.PI * 2);
      ctx.fill();
    });
  };

  const drawVehicles = (ctx, vehicles, alerts, selectedId, flashTimer) => {
    if (!vehicles) return;

    vehicles.forEach(v => {
      ctx.save();
      ctx.translate(v.x, v.y);
      ctx.rotate(v.angle);

      const width = v.type === 'ambulance' ? 24 : 20;
      const height = v.type === 'ambulance' ? 12 : 10;

      // 1. Draw vehicle body
      ctx.fillStyle = v.color;
      ctx.fillRect(-width/2, -height/2, width, height);

      // 2. Draw Windshield (black block at front)
      ctx.fillStyle = '#1e293b';
      ctx.fillRect(width/4, -height/2 + 1, width/6, height - 2);

      // 3. Draw headlights/taillights
      if (v.state === 'braking' || v.state === 'stopped') {
        // Red taillights
        ctx.fillStyle = '#ef4444';
        ctx.fillRect(-width/2, -height/2 + 1, 1.5, 2);
        ctx.fillRect(-width/2, height/2 - 3, 1.5, 2);
      } else {
        // Standard headlights (yellow)
        ctx.fillStyle = '#fef08a';
        ctx.fillRect(width/2 - 1.5, -height/2 + 1, 1.5, 2);
        ctx.fillRect(width/2 - 1.5, height/2 - 3, 1.5, 2);
      }

      // 4. Special Ambulance details
      if (v.type === 'ambulance') {
        // White cross in center
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(-2, -4, 4, 8);
        ctx.fillRect(-4, -2, 8, 4);

        // Flashing Light Bar
        const lightColor = flashTimer === 0 ? '#3b82f6' : '#ef4444'; // Blue / Red toggled
        ctx.fillStyle = lightColor;
        ctx.fillRect(-1, -height/2, 2, height);
      }

      // 5. Draw selector outline if selected
      if (v.id === selectedId) {
        ctx.strokeStyle = '#3b82f6'; // Neon Blue selector
        ctx.lineWidth = 1.5;
        ctx.strokeRect(-width/2 - 2, -height/2 - 2, width + 4, height + 4);
      }

      ctx.restore();

      // 6. Draw Collision Hazard alert box (external of transform)
      if (alerts && alerts[v.id]) {
        const alert = alerts[v.id];
        ctx.save();
        ctx.strokeStyle = '#ef4444'; // Alarm Red
        ctx.lineWidth = 1.5;
        ctx.setLineDash([2, 2]);
        ctx.beginPath();
        ctx.arc(v.x, v.y, 16, 0, Math.PI * 2);
        ctx.stroke();

        // Print Risk text
        ctx.fillStyle = '#f87171';
        ctx.font = '8px Inter';
        ctx.fillText(`${alert.risk}% Risk`, v.x + 18, v.y - 4);
        ctx.fillText(`TTC: ${alert.ttc}s`, v.x + 18, v.y + 6);
        ctx.restore();
      }
    });
  };

  const drawWeather = (ctx, weather, w, h) => {
    if (weather === 'rain') {
      ctx.strokeStyle = 'rgba(156, 163, 175, 0.15)';
      ctx.lineWidth = 1;
      ctx.beginPath();
      // Draw random streaks
      for (let i = 0; i < 40; i++) {
        const rx = Math.random() * 1000;
        const ry = Math.random() * 800;
        ctx.moveTo(rx, ry);
        ctx.lineTo(rx - 10, ry + 20);
      }
      ctx.stroke();
    } else if (weather === 'fog') {
      // Gray misty layer
      ctx.fillStyle = 'rgba(107, 114, 128, 0.25)';
      ctx.fillRect(0, 0, 1000, 800);
    }
  };

  // Mouse Handlers for zoom and pan
  const handleMouseDown = (e) => {
    setIsDragging(true);
    setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
  };

  const handleMouseMove = (e) => {
    if (!isDragging) return;
    setPan({
      x: e.clientX - dragStart.x,
      y: e.clientY - dragStart.y
    });
  };

  const handleMouseUp = () => {
    setIsDragging(false);
  };

  const handleWheel = (e) => {
    e.preventDefault();
    const zoomFactor = 1.1;
    if (e.deltaY < 0) {
      setZoom((prev) => Math.min(prev * zoomFactor, 3.0));
    } else {
      setZoom((prev) => Math.max(prev / zoomFactor, 0.6));
    }
  };

  // Click to Select Vehicle
  const handleClick = (e) => {
    const rect = canvasRef.current.getBoundingClientRect();
    // Compute absolute click coordinate relative to canvas bounds and transformations
    const clickX = (e.clientX - rect.left - pan.x) / zoom;
    const clickY = (e.clientY - rect.top - pan.y) / zoom;

    let clickedVehicle = null;
    let minDist = 20.0; // Click tolerance radius in pixels

    vehicles.forEach(v => {
      const dist = Math.sqrt((v.x - clickX)**2 + (v.y - clickY)**2);
      if (dist < minDist) {
        minDist = dist;
        clickedVehicle = v;
      }
    });

    if (clickedVehicle) {
      onSelectVehicle(clickedVehicle.id);
    } else {
      onSelectVehicle(null);
    }
  };

  const resetViewport = () => {
    setZoom(1.0);
    setPan({ x: 0, y: 0 });
  };

  return (
    <div className="relative border border-slate-800 rounded-xl overflow-hidden bg-slate-950 flex-1 flex flex-col">
      <div className="absolute top-4 left-4 z-10 flex gap-2">
        <button 
          onClick={resetViewport} 
          className="px-3 py-1.5 bg-slate-900/80 hover:bg-slate-800 text-xs font-medium text-slate-300 rounded border border-white/5 backdrop-blur-sm transition-all"
        >
          Reset View
        </button>
        <div className="px-3 py-1.5 bg-slate-900/80 text-xs font-semibold text-slate-400 rounded border border-white/5 backdrop-blur-sm flex items-center gap-1.5">
          <span>Zoom: {Math.round(zoom * 100)}%</span>
        </div>
      </div>
      <canvas
        ref={canvasRef}
        width={1000}
        height={800}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onWheel={handleWheel}
        onClick={handleClick}
        className={`w-full h-full object-cover select-none ${isDragging ? 'cursor-grabbing' : 'cursor-grab'}`}
      />
    </div>
  );
}
