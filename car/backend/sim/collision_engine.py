import math
from backend.sim.vehicle import Vehicle

class CollisionPredictionEngine:

    def __init__(self, ttc_threshold=3.0, collision_radius=18.0):
        self.ttc_threshold = ttc_threshold      # Seconds to forecast
        self.collision_radius = collision_radius  # Distance in pixels considered a collision

    def predict_collisions(self, vehicles, pedestrians=None, dt_step=0.2):
        """
        Projects trajectories for all vehicles and predicts potential collisions.
        Returns a dict of vehicle_id -> alert details.
        """
        alerts = {}
        pedestrians = pedestrians or []
        
        # 1. Project trajectories for all vehicles
        # Each vehicle trajectory will be a list of (t, x, y, angle)
        trajectories = {}
        steps = int(self.ttc_threshold / dt_step)
        
        for v in vehicles:
            if v.state == "collision":
                continue
            traj = []
            # Ego dynamics projection
            curr_x, curr_y = v.x, v.y
            curr_speed = v.speed
            curr_angle = v.angle
            
            for step in range(steps + 1):
                t = step * dt_step
                # Simple constant velocity projection
                px = curr_x + curr_speed * math.cos(curr_angle) * t
                py = curr_y + curr_speed * math.sin(curr_angle) * t
                traj.append((t, px, py))
            trajectories[v.id] = traj

        # 2. Check for vehicle-to-vehicle collision risks
        n_vehicles = len(vehicles)
        for i in range(n_vehicles):
            v1 = vehicles[i]
            if v1.id not in trajectories:
                continue
                
            min_ttc = 999.0
            risk_source = None
            risk_type = None
            
            for j in range(n_vehicles):
                if i == j:
                    continue
                v2 = vehicles[j]
                if v2.id not in trajectories:
                    continue
                    
                # Evaluate trajectory overlap
                traj1 = trajectories[v1.id]
                traj2 = trajectories[v2.id]
                
                for step in range(len(traj1)):
                    t, x1, y1 = traj1[step]
                    _, x2, y2 = traj2[step]
                    
                    dist = math.sqrt((x1 - x2)**2 + (y1 - y2)**2)
                    # Check if bounding volumes overlap
                    if dist < self.collision_radius:
                        if t < min_ttc:
                            min_ttc = t
                            risk_source = v2
                            risk_type = "vehicle"
                        break

            # 3. Check for vehicle-to-pedestrian collision risks
            for p in pedestrians:
                # Project pedestrian (constant velocity or static)
                # Let's assume pedestrians walk across crosswalks
                p_x, p_y = p.get('x'), p.get('y')
                p_vx, p_vy = p.get('vx', 0.0), p.get('vy', 0.0)
                
                traj1 = trajectories[v1.id]
                for step in range(len(traj1)):
                    t, x1, y1 = traj1[step]
                    px = p_x + p_vx * t
                    py = p_y + p_vy * t
                    
                    dist = math.sqrt((x1 - px)**2 + (y1 - py)**2)
                    if dist < (self.collision_radius + 6.0):  # Pedestrian radius
                        if t < min_ttc:
                            min_ttc = t
                            risk_source = p
                            risk_type = "pedestrian"
                        break

            # 4. Formulate safety warning if risk exceeds threshold
            if min_ttc <= self.ttc_threshold:
                # Calculate risk percentage: 100% at TTC = 0s, 0% at TTC = ttc_threshold
                risk_score = int((1.0 - (min_ttc / self.ttc_threshold)) * 100)
                
                # Recommend evasive action
                recommended_action = "Brake"
                
                # Check if we can change lanes to avoid it
                if risk_type == "vehicle" and isinstance(risk_source, Vehicle):
                    # If conflict vehicle is directly ahead on same road/lane
                    if v1.current_edge == risk_source.current_edge:
                        # Try to suggest lane change if adjacent lane is clear
                        if v1.current_lane == 0:
                            recommended_action = "Move Right"
                        elif v1.current_lane == 1:
                            recommended_action = "Move Left"
                
                alerts[v1.id] = {
                    "ttc": round(min_ttc, 2),
                    "risk": risk_score,
                    "target_action": recommended_action,
                    "source_id": risk_source.id if hasattr(risk_source, 'id') else 'pedestrian',
                    "source_type": risk_type
                }
                
                # Update vehicle object metrics
                v1.time_to_collision = min_ttc
                v1.collision_risk = risk_score
            else:
                v1.time_to_collision = 999.0
                v1.collision_risk = 0.0
                
        return alerts
