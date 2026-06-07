import math
import random
import numpy as np

class Vehicle:
    def __init__(self, vehicle_id, vehicle_type, route, start_lane=0, color=None, is_rl=False):
        self.id = vehicle_id
        self.type = vehicle_type  # 'standard', 'ambulance', 'autonomous'
        self.is_ambulance = (vehicle_type == 'ambulance')
        self.is_rl = is_rl
        
        self.route = route  # List of edge IDs, e.g. ['B_N1_J_1_1', 'J_1_1_J_1_2', ...]
        self.current_route_index = 0
        self.current_edge = route[0] if route else None
        self.current_lane = start_lane
        self.target_lane = start_lane
        
        # Position along the current edge (meters or pixels)
        self.position_s = 0.0
        
        # Kinematics
        self.speed = 15.0 if self.is_ambulance else 10.0  # pixels/s
        self.target_speed = 35.0 if self.is_ambulance else 20.0  # desired speed
        self.max_accel = 3.0  # pixels/s^2
        self.max_decel = 5.0  # pixels/s^2
        
        # Physical dimensions (pixels)
        self.length = 24 if self.is_ambulance else 20
        self.width = 12 if self.is_ambulance else 10
        
        # Visual color
        if color:
            self.color = color
        else:
            if self.is_ambulance:
                self.color = "#E74C3C"  # Emergency Red/Orange
            elif self.is_rl:
                self.color = "#3498DB"  # Blue for RL
            else:
                # Real-world colors: concrete gray, obsidian black, pearl white, deep red, silver, dark blue
                self.color = random.choice(["#34495E", "#2C3E50", "#7F8C8D", "#BDC3C7", "#C0392B", "#2980B9"])
        
        # Lane change state
        self.lane_offset = 0.0  # 0.0 means centered on current_lane
        self.lane_change_duration = 0.0  # Time remaining in lane change (seconds)
        self.lane_change_speed = 4.0  # rate of offset transition (pixels/s)
        
        # Coordinates (will be computed from road layout in update)
        self.x = 0.0
        self.y = 0.0
        self.angle = 0.0
        
        # Driver State
        self.state = "normal"  # "normal", "braking", "stopped", "yielding", "collision"
        self.collision_cooldown = 0.0
        
        # Sensors and logs
        self.time_in_sim = 0.0
        self.distance_traveled = 0.0
        self.time_to_collision = 999.0
        self.collision_risk = 0.0
        self.target_action = None  # RL action suggestion
        self.yield_multiplier = 1.0  # slowing down factor

    def update_kinematics(self, lead_vehicle, lead_distance, signal_state, distance_to_signal, dt, weather="clear"):
        """
        Updates the speed and position of the vehicle using the Intelligent Driver Model (IDM).
        """
        self.time_in_sim += dt
        
        # 1. Base Parameters
        s_0 = 15.0  # Minimum bumper-to-bumper distance (pixels)
        T = 1.0     # Safe time headway (seconds)
        delta = 4   # Acceleration exponent
        
        # Adjust target speed based on weather and type
        weather_limit = 1.0
        if weather == "rain":
            weather_limit = 0.75
        elif weather == "fog":
            weather_limit = 0.6
            
        v_0 = self.target_speed * weather_limit * self.yield_multiplier
        if self.state == "collision":
            self.speed = 0.0
            return
            
        # 2. Acceleration calculation (IDM)
        # Accel from free road
        accel_free = self.max_accel * (1.0 - (max(0.0, self.speed) / max(0.1, v_0)) ** delta)
        
        # Accel from leading vehicle
        accel_interaction = 0.0
        if lead_vehicle is not None:
            s = lead_distance - (self.length / 2 + lead_vehicle.length / 2)
            s = max(1.0, s)
            
            delta_v = self.speed - lead_vehicle.speed
            s_star = s_0 + self.speed * T + (self.speed * delta_v) / (2.0 * math.sqrt(self.max_accel * self.max_decel))
            accel_interaction = -self.max_accel * (s_star / s) ** 2
            
        # 3. Accel from traffic light signal
        accel_signal = 0.0
        # If signal is Red or Yellow, treat it as a stationary virtual vehicle
        if signal_state in ["red", "yellow"] and distance_to_signal is not None:
            # Only react if the signal is ahead of us and within sensor range (e.g. 150px)
            if 0 <= distance_to_signal < 150:
                s_sig = distance_to_signal - (self.length / 2)
                s_sig = max(1.0, s_sig)
                
                # Desired deceleration to stop at the light
                delta_v = self.speed  # velocity difference with stationary stop line
                s_star_sig = s_0 + self.speed * T + (self.speed * delta_v) / (2.0 * math.sqrt(self.max_accel * self.max_decel))
                
                # Amplify braking as we get closer to red light to avoid overshooting
                accel_signal = -self.max_accel * (s_star_sig / s_sig) ** 2
                
                # If we're already very close and speed is tiny, force stop
                if s_sig < 5.0 and self.speed < 2.0:
                    accel_signal = -self.speed / dt  # Bring to immediate stop
        
        # Total acceleration
        total_accel = accel_free + accel_interaction + accel_signal
        
        # RL Overrides (if vehicle is controlled by PPO model)
        if self.is_rl and self.target_action is not None:
            # Actions: 0: Brake, 1: Accelerate, 2: Move Left, 3: Move Right, 4: Maintain Speed
            if self.target_action == 0:  # Brake hard
                total_accel = -self.max_decel
            elif self.target_action == 1:  # Accelerate
                if self.speed >= v_0:
                    total_accel = 0.0  # Cap speed at target speed
                else:
                    total_accel = self.max_accel
            elif self.target_action == 4:  # Maintain speed (zero accel approximately)
                total_accel = 0.0
                
        # Limit acceleration & deceleration
        total_accel = max(-self.max_decel, min(self.max_accel, total_accel))
        
        # Update speed
        prev_speed = self.speed
        self.speed += total_accel * dt
        self.speed = max(0.0, self.speed)  # No reverse driving
        
        # Update state descriptor
        if total_accel < -1.5:
            self.state = "braking"
        elif self.speed < 0.1:
            self.state = "stopped"
        elif self.yield_multiplier < 0.9:
            self.state = "yielding"
        else:
            self.state = "normal"
            
        # Update distance along the edge
        avg_speed = (prev_speed + self.speed) / 2.0
        ds = avg_speed * dt
        self.position_s += ds
        self.distance_traveled += ds

    def update_lane_changing(self, dt):
        """
        Interpolates the lane offset during a lane change.
        """
        if self.current_lane != self.target_lane:
            # We are changing lanes
            target_offset_diff = (self.target_lane - self.current_lane) * 12.0  # Lane width is 12 pixels
            
            # Move lane_offset towards target_offset_diff
            step = self.lane_change_speed * 12.0 * dt
            if abs(self.lane_offset - target_offset_diff) <= step:
                # Finished lane change
                self.current_lane = self.target_lane
                self.lane_offset = 0.0
            else:
                if self.lane_offset < target_offset_diff:
                    self.lane_offset += step
                else:
                    self.lane_offset -= step
        else:
            # Keep aligning back to center if offset exists
            if self.lane_offset != 0.0:
                step = self.lane_change_speed * 12.0 * dt
                if abs(self.lane_offset) <= step:
                    self.lane_offset = 0.0
                else:
                    self.lane_offset -= math.copysign(step, self.lane_offset)

    def change_lane(self, direction, num_lanes=2):
        """
        Triggers a lane change if possible.
        direction: 'left' or 'right'
        """
        if self.current_lane != self.target_lane:
            return False  # Already in a lane change
            
        if direction == "left" and self.current_lane > 0:
            self.target_lane = self.current_lane - 1
            return True
        elif direction == "right" and self.current_lane < num_lanes - 1:
            self.target_lane = self.current_lane + 1
            return True
            
        return False

    def compute_spatial_coordinates(self, edge_geometry):
        """
        Calculates the x, y and heading angle of the vehicle on the map using the edge geometry.
        edge_geometry: ((x1, y1), (x2, y2)) road endpoints
        """
        (x1, y1), (x2, y2) = edge_geometry
        dx = x2 - x1
        dy = y2 - y1
        length = math.sqrt(dx**2 + dy**2)
        
        if length == 0:
            self.x, self.y = x1, y1
            self.angle = 0.0
            return
            
        # Direction unit vectors
        ux = dx / length
        uy = dy / length
        
        # Normal vectors (pointing to the right of travel direction)
        nx = -uy
        ny = ux
        
        # Base offset of road to separate it from the opposite direction (e.g. 12 pixels shift)
        road_center_shift = 12.0
        rx = x1 + nx * road_center_shift + ux * self.position_s
        ry = y1 + ny * road_center_shift + uy * self.position_s
        
        # Lane offset calculation
        # Lane width is 12 pixels
        # Lane 0: center offset -6
        # Lane 1: center offset +6
        lane_center_offset = (self.current_lane - 0.5) * 12.0
        
        # Total lateral offset = lane center offset + dynamic lane changing offset
        total_lateral_offset = lane_center_offset + self.lane_offset
        
        self.x = rx + nx * total_lateral_offset
        self.y = ry + ny * total_lateral_offset
        self.angle = math.atan2(dy, dx)
