import networkx as nx
import math
import random
import time
import logging
import numpy as np
from backend.sim.vehicle import Vehicle
from backend.sim.traffic_light import TrafficLightJunction
from backend.sim.collision_engine import CollisionPredictionEngine
from backend.sim.green_corridor import GreenCorridorManager
from backend.db.database import DatabaseManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CitySimulation")

class RoadNetwork:
    def __init__(self):
        self.graph = nx.DiGraph()
        self.junctions = {}  # junction_id -> TrafficLightJunction
        self.nodes = {}      # node_id -> (x, y)
        self.edges = {}      # edge_id -> {details}
        self.build_network()

    def build_network(self):
        # 1. Define nodes (9 junctions + 12 boundaries)
        # Junctions (3x3 grid)
        junction_coords = {
            "J_1_1": (150.0, 150.0), "J_1_2": (500.0, 150.0), "J_1_3": (850.0, 150.0),
            "J_2_1": (150.0, 400.0), "J_2_2": (500.0, 400.0), "J_2_3": (850.0, 400.0),
            "J_3_1": (150.0, 650.0), "J_3_2": (500.0, 650.0), "J_3_3": (850.0, 650.0),
        }
        
        # Boundaries (edges of the map)
        boundary_coords = {
            "B_N1": (150.0, 0.0),    "B_N2": (500.0, 0.0),    "B_N3": (850.0, 0.0),
            "B_S1": (150.0, 800.0),  "B_S2": (500.0, 800.0),  "B_S3": (850.0, 800.0),
            "B_W1": (0.0, 150.0),    "B_W2": (0.0, 400.0),    "B_W3": (0.0, 650.0),
            "B_E1": (1000.0, 150.0), "B_E2": (1000.0, 400.0), "B_E3": (1000.0, 650.0),
        }
        
        self.nodes.update(junction_coords)
        self.nodes.update(boundary_coords)
        
        # Register nodes in graph
        for node_id, coord in self.nodes.items():
            self.graph.add_node(node_id, pos=coord)
            # Create a traffic light for junctions
            if node_id.startswith("J_"):
                self.junctions[node_id] = TrafficLightJunction(node_id)

        # 2. Helper to add bidirectional roads
        def add_bidirectional_road(u, v):
            (x1, y1) = self.nodes[u]
            (x2, y2) = self.nodes[v]
            length = math.sqrt((x1-x2)**2 + (y1-y2)**2)
            
            # Determine directions at arrival junctions
            # Road u -> v
            dx, dy = x2 - x1, y2 - y1
            dir_v = "W" if dx > 0 else "E" if dx < 0 else "N" if dy > 0 else "S"
            edge_id_uv = f"{u}_to_{v}"
            self.graph.add_edge(u, v, id=edge_id_uv, weight=length, base_weight=length)
            self.edges[edge_id_uv] = {
                "id": edge_id_uv, "from": u, "to": v,
                "geometry": ((x1, y1), (x2, y2)), "length": length,
                "incoming_direction": dir_v, "current_weight": length,
                "base_weight": length
            }
            
            # Road v -> u
            dir_u = "E" if dx > 0 else "W" if dx < 0 else "S" if dy > 0 else "N"
            edge_id_vu = f"{v}_to_{u}"
            self.graph.add_edge(v, u, id=edge_id_vu, weight=length, base_weight=length)
            self.edges[edge_id_vu] = {
                "id": edge_id_vu, "from": v, "to": u,
                "geometry": ((x2, y2), (x1, y1)), "length": length,
                "incoming_direction": dir_u, "current_weight": length,
                "base_weight": length
            }


        # 3. Add all roads connecting boundaries to junctions
        add_bidirectional_road("B_N1", "J_1_1")
        add_bidirectional_road("B_N2", "J_1_2")
        add_bidirectional_road("B_N3", "J_1_3")
        add_bidirectional_road("J_3_1", "B_S1")
        add_bidirectional_road("J_3_2", "B_S2")
        add_bidirectional_road("J_3_3", "B_S3")
        add_bidirectional_road("B_W1", "J_1_1")
        add_bidirectional_road("B_W2", "J_2_1")
        add_bidirectional_road("B_W3", "J_3_1")
        add_bidirectional_road("J_1_3", "B_E1")
        add_bidirectional_road("J_2_3", "B_E2")
        add_bidirectional_road("J_3_3", "B_E3")

        # 4. Add inner grid connections
        # Horizontal rows
        add_bidirectional_road("J_1_1", "J_1_2")
        add_bidirectional_road("J_1_2", "J_1_3")
        add_bidirectional_road("J_2_1", "J_2_2")
        add_bidirectional_road("J_2_2", "J_2_3")
        add_bidirectional_road("J_3_1", "J_3_2")
        add_bidirectional_road("J_3_2", "J_3_3")
        # Vertical columns
        add_bidirectional_road("J_1_1", "J_2_1")
        add_bidirectional_road("J_2_1", "J_3_1")
        add_bidirectional_road("J_1_2", "J_2_2")
        add_bidirectional_road("J_2_2", "J_3_2")
        add_bidirectional_road("J_1_3", "J_2_3")
        add_bidirectional_road("J_2_3", "J_3_3")


class CitySimulation:
    def __init__(self, headless=False):
        self.headless = headless
        self.network = RoadNetwork()
        self.vehicles = []
        self.pedestrians = []
        self.weather = "clear"
        self.target_vehicle_count = 35
        self.collisions_avoided_count = 0
        self.emergency_trips = 0
        self.emergency_response_times = []  # Time taken for ambulance trips
        
        self.collision_engine = CollisionPredictionEngine()
        self.green_corridor_manager = GreenCorridorManager(self.network)
        self.db = DatabaseManager()
        
        # Keep track of active alerts and metrics
        self.active_alerts = {}
        self.sim_time = 0.0
        self.last_metrics_log_time = 0.0
        self.ambulance_spawn_time = 0.0

        # Spawning boundaries helper lists
        self.entrances = ["B_N1", "B_N2", "B_N3", "B_W1", "B_W2", "B_W3", "B_S1", "B_S2", "B_S3", "B_E1", "B_E2", "B_E3"]
        self.exits = ["B_N1", "B_N2", "B_N3", "B_W1", "B_W2", "B_W3", "B_S1", "B_S2", "B_S3", "B_E1", "B_E2", "B_E3"]
        
        # Adaptive difficulty and survival rate tracking
        self.completed_trips_history = []  # last 50 outcomes: True for success, False for collision
        self.target_difficulty = 3  # Start at difficulty level 3
        
    def reset(self):
        self.vehicles.clear()
        self.pedestrians.clear()
        self.weather = "clear"
        self.sim_time = 0.0
        self.collisions_avoided_count = 0
        self.active_alerts.clear()
        self.green_corridor_manager.deactivate_corridor()
        
        # Populate initial vehicles
        for i in range(self.target_vehicle_count):
            self.spawn_random_vehicle(f"car_{i}")
            
    def get_vehicle(self, v_id):
        for v in self.vehicles:
            if v.id == v_id:
                return v
        return None

    def spawn_random_vehicle(self, v_id, vehicle_type="standard", is_rl=False, force=False):
        # Choose a path that starts at an entrance and ends at a different exit
        random.shuffle(self.entrances)
        random.shuffle(self.exits)
        
        for start in self.entrances:
            for end in self.exits:
                if start == end:
                    continue
                try:
                    # Dijkstra shortest path based on current road weights
                    node_path = nx.shortest_path(self.network.graph, start, end, weight='weight')
                    route = []
                    for k in range(len(node_path) - 1):
                        route.append(f"{node_path[k]}_to_{node_path[k+1]}")
                        
                    # Spawning Proximity Check: prevent vehicles from overlapping at start
                    first_edge = route[0]
                    edge_length = self.network.edges[first_edge]["length"]
                    
                    # Find a free position along the first edge (spaced at least 35px apart)
                    spawn_pos = None
                    for pos in [0.0, 35.0, 70.0, 105.0]:
                        if pos + 20.0 > edge_length:
                            break
                        pos_occupied = False
                        for existing_v in self.vehicles:
                            if existing_v.current_edge == first_edge and abs(existing_v.position_s - pos) < 35.0:
                                pos_occupied = True
                                break
                        if not pos_occupied:
                            spawn_pos = pos
                            break
                            
                    if spawn_pos is None:
                        if not force:
                            continue
                        else:
                            spawn_pos = 0.0
                            
                    # Choose a lane
                    lane = random.choice([0, 1])
                    v = Vehicle(v_id, vehicle_type, route, start_lane=lane, is_rl=is_rl)
                    v.position_s = spawn_pos
                    
                    # Compute initial geometry
                    geom = self.network.edges[route[0]]["geometry"]
                    v.compute_spatial_coordinates(geom)
                    
                    self.vehicles.append(v)
                    return v
                except nx.NetworkXNoPath:
                    continue
        return None

    def spawn_ego_vehicle(self, ego_id):
        """
        Forces spawning of an autonomous vehicle controlled by the RL brain.
        """
        # Remove any existing vehicle with this ID
        self.vehicles = [v for v in self.vehicles if v.id != ego_id]
        return self.spawn_random_vehicle(ego_id, vehicle_type="autonomous", is_rl=True, force=True)

    def spawn_ambulance(self):
        """
        Spawns an emergency vehicle with active green corridor routing.
        """
        # Clean up old ambulance if present
        self.vehicles = [v for v in self.vehicles if v.id != "ambulance"]
        
        # Start north, go south
        start = "B_N1"
        end = "B_S3"
        try:
            node_path = nx.shortest_path(self.network.graph, start, end, weight='base_weight')
            route = []
            for k in range(len(node_path) - 1):
                route.append(f"{node_path[k]}_to_{node_path[k+1]}")
                
            amb = Vehicle("ambulance", "ambulance", route, start_lane=0)
            
            geom = self.network.edges[route[0]]["geometry"]
            amb.compute_spatial_coordinates(geom)
            
            self.vehicles.append(amb)
            self.ambulance_spawn_time = self.sim_time
            self.green_corridor_manager.activate_corridor(amb)
            return amb
        except Exception as e:
            logger.error(f"Failed to spawn ambulance: {str(e)}")
        return None

    def spawn_pedestrian(self):
        """
        Spawns a pedestrian walking across a random crosswalk near a junction.
        """
        junctions = list(self.network.junctions.keys())
        j_id = random.choice(junctions)
        jx, jy = self.network.nodes[j_id]
        
        # Crosswalk offsets
        offset = 40.0
        # A pedestrian starts on one sidewalk and crosses to the other side
        # Let's cross East-West at the North side of the junction
        px = jx - offset
        py = jy - offset
        vx = 15.0  # Walking speed (pixels/s)
        vy = 0.0
        
        p = {
            "id": f"ped_{int(time.time() * 1000) % 10000}",
            "x": px,
            "y": py,
            "vx": vx,
            "vy": vy,
            "target_x": jx + offset,
            "target_y": jy - offset,
            "time_alive": 0.0
        }
        self.pedestrians.append(p)

    def step(self, dt):
        self.sim_time += dt
        
        # 1. Update traffic lights
        for junction in self.network.junctions.values():
            junction.update(dt)
            
        # 2. Update bottleneck weights based on vehicle density
        self.update_road_weights()

        # 3. Update Green Corridor Manager
        self.green_corridor_manager.update(self.vehicles, dt)
        
        # 4. Predict collision risks
        self.active_alerts = self.collision_engine.predict_collisions(self.vehicles, self.pedestrians)
        
        # Track if alerts were successfully resolved (safety score calculation helper)
        for v_id, alert in list(self.active_alerts.items()):
            if alert["risk"] > 80:
                v = self.get_vehicle(v_id)
                if v and v.state in ["braking", "stopped", "yielding"]:
                    # Successfully mitigated!
                    self.collisions_avoided_count += 1
                    # Remove warning once speed is reduced safely
                    if v.speed < 2.0:
                        self.active_alerts.pop(v_id, None)

        # 5. Move pedestrians
        active_p = []
        for p in self.pedestrians:
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["time_alive"] += dt
            
            # Check if pedestrian reached target
            dist_to_target = math.sqrt((p["x"] - p["target_x"])**2 + (p["y"] - p["target_y"])**2)
            if dist_to_target > 5.0 and p["time_alive"] < 10.0:
                active_p.append(p)
        self.pedestrians = active_p

        # 6. Update vehicle kinetics
        dead_vehicles = []
        
        for v in self.vehicles:
            if v.state == "collision":
                v.collision_cooldown -= dt
                if v.collision_cooldown <= 0:
                    dead_vehicles.append(v)
                continue
                
            # Find lead vehicle and distance on same edge & lane
            lead_veh, lead_dist = self.find_leading_vehicle(v)
            
            # Find next traffic light and distance
            dist_sig, sig_state = self.find_next_traffic_light(v)
            
            # Apply kinematics (IDM model)
            v.update_kinematics(lead_veh, lead_dist, sig_state, dist_sig, dt, self.weather)
            
            # Interpolate lane change lateral offsets
            v.update_lane_changing(dt)
            
            # Compute x, y coordinates
            geom = self.network.edges[v.current_edge]["geometry"]
            v.compute_spatial_coordinates(geom)
            
            # Check route transition
            edge_length = self.network.edges[v.current_edge]["length"]
            if v.position_s >= edge_length:
                v.current_route_index += 1
                if v.current_route_index >= len(v.route):
                    # Finished route!
                    dead_vehicles.append(v)
                    if v.id == "ambulance":
                        self.emergency_trips += 1
                        trip_time = self.sim_time - self.ambulance_spawn_time
                        self.emergency_response_times.append(trip_time)
                    else:
                        # Log success outcome
                        self.completed_trips_history.append(True)
                        if len(self.completed_trips_history) > 50:
                            self.completed_trips_history.pop(0)
                else:
                    v.current_edge = v.route[v.current_route_index]
                    v.position_s = 0.0
                    
            # Log step telemetry to SQLite for autonomous vehicles
            if v.is_rl or v.type == "autonomous":
                # Calculate simple inputs
                outcome = "success" if v.state == "normal" else v.state
                self.db.log_driving_step(
                    vehicle_id=v.id,
                    speed=v.speed,
                    lane=v.current_lane,
                    weather=self.weather,
                    obstacle_dist=lead_dist if lead_dist is not None else 999.0,
                    action=v.target_action or 4,
                    reward=0.0,  # GymEnv will calculate actual rewards
                    outcome=outcome
                )

        # 7. Check for actual physical collisions
        self.check_physical_collisions()

        # Remove dead/completed vehicles and spawn replacements
        for dv in dead_vehicles:
            if dv in self.vehicles:
                self.vehicles.remove(dv)
                
        # Spawn replacements to maintain target vehicle density
        if len(self.vehicles) < self.target_vehicle_count:
            # Generate a new unique ID
            new_id = f"car_{int(time.time() * 1000) % 10000}"
            self.spawn_random_vehicle(new_id)
            
        # Log summary metrics and check adaptive difficulty every 5 seconds
        if self.sim_time - self.last_metrics_log_time >= 5.0:
            self.update_adaptive_difficulty()
            self.log_simulation_analytics()
            self.last_metrics_log_time = self.sim_time

    def find_leading_vehicle(self, ego):
        """
        Locates the closest vehicle in front of the ego vehicle in the same lane.
        Checks both current edge and next edges along the route.
        """
        closest_veh = None
        closest_dist = 999.0
        
        # 1. Check current edge
        for v in self.vehicles:
            if v.id == ego.id or v.state == "collision":
                continue
            if v.current_edge == ego.current_edge and v.current_lane == ego.current_lane:
                dist = v.position_s - ego.position_s
                # Must be in front
                if 0 < dist < closest_dist:
                    closest_dist = dist
                    closest_veh = v
                    
        # 2. Check next edge in route if nothing found within current edge sensor range
        if closest_dist > 150.0 and ego.current_route_index + 1 < len(ego.route):
            next_edge = ego.route[ego.current_route_index + 1]
            for v in self.vehicles:
                if v.state == "collision":
                    continue
                if v.current_edge == next_edge and v.current_lane == ego.current_lane:
                    # distance is remaining distance on current edge + position on next edge
                    curr_edge_len = self.network.edges[ego.current_edge]["length"]
                    dist = (curr_edge_len - ego.position_s) + v.position_s
                    if 0 < dist < closest_dist:
                        closest_dist = dist
                        closest_veh = v
                        
        if closest_dist < 999.0:
            return closest_veh, closest_dist
        return None, None

    def find_next_traffic_light(self, ego):
        """
        Returns (distance_to_signal, state) for the next traffic light along the ego's route.
        """
        curr_edge_details = self.network.edges[ego.current_edge]
        target_node = curr_edge_details["to"]
        
        # If target node is a junction, the traffic signal is at the end of the current edge
        if target_node in self.network.junctions:
            junction = self.network.junctions[target_node]
            incoming_dir = curr_edge_details["incoming_direction"]
            
            sig_state = junction.get_signal_state(ego.current_edge, incoming_dir)
            dist_to_signal = curr_edge_details["length"] - ego.position_s
            return dist_to_signal, sig_state
            
        return None, None

    def check_physical_collisions(self):
        """
        Evaluates physical bounding boxes to flag actual accidents.
        """
        n_vehicles = len(self.vehicles)
        for i in range(n_vehicles):
            v1 = self.vehicles[i]
            if v1.state == "collision":
                continue
            for j in range(i + 1, n_vehicles):
                v2 = self.vehicles[j]
                if v2.state == "collision":
                    continue
                    
                dist = math.sqrt((v1.x - v2.x)**2 + (v1.y - v2.y)**2)
                # Bounding circle overlap
                if dist < 16.0:
                    logger.warning(f"Accident detected between {v1.id} and {v2.id}!")
                    v1.state = "collision"
                    v1.collision_cooldown = 4.0  # Remain on screen for 4s
                    v1.speed = 0.0
                    
                    v2.state = "collision"
                    v2.collision_cooldown = 4.0
                    v2.speed = 0.0
                    
                    # Log collision outcomes
                    self.completed_trips_history.extend([False, False])
                    while len(self.completed_trips_history) > 50:
                        self.completed_trips_history.pop(0)

    def get_survival_rate(self):
        if not self.completed_trips_history:
            return 100.0
        return (sum(1 for x in self.completed_trips_history if x) / len(self.completed_trips_history)) * 100.0

    def update_adaptive_difficulty(self):
        # Only adjust difficulty if we have enough sample size (e.g. 10 events)
        if len(self.completed_trips_history) < 10:
            return
        
        rate = self.get_survival_rate()
        # If survival rate is high (> 85%), increase difficulty
        if rate > 85.0:
            if self.target_difficulty < 10:
                self.target_difficulty += 1
                logger.info(f"Survival rate high ({rate:.1f}%). Increasing target difficulty to {self.target_difficulty}.")
                # Clear history so we evaluate new difficulty fairly
                self.completed_trips_history.clear()
        # If survival rate is low (< 65%), decrease difficulty
        elif rate < 65.0:
            if self.target_difficulty > 1:
                self.target_difficulty -= 1
                logger.info(f"Survival rate low ({rate:.1f}%). Decreasing target difficulty to {self.target_difficulty}.")
                self.completed_trips_history.clear()

    def update_road_weights(self):
        """
        Implements dynamic bottleneck pricing.
        Weights of edges are increased relative to the density of traffic.
        """
        # Count vehicles per edge
        vehicle_counts = {edge_id: 0 for edge_id in self.network.edges}
        for v in self.vehicles:
            if v.current_edge in vehicle_counts:
                vehicle_counts[v.current_edge] += 1
                
        # Adjust NetworkX edge weights
        for edge_id, edge in self.network.edges.items():
            density = vehicle_counts[edge_id]
            base_w = edge["base_weight"]
            
            # Bottleneck multiplier: edges with many cars become 'expensive' for routing
            # Multiplier ranges from 1.0 (empty) to 3.0+ (clogged)
            multiplier = 1.0 + (density * 0.5)
            new_weight = base_w * multiplier
            
            edge["current_weight"] = new_weight
            # Update the NetworkX graph edge weight dynamically
            u, v = edge["from"], edge["to"]
            self.network.graph[u][v]["weight"] = new_weight

    def log_simulation_analytics(self):
        """
        Compiles and logs analytical metrics summaries.
        """
        active_veh = len(self.vehicles)
        
        # Calculate Safety Score: starts at 100%, deducts points for crashes
        crashed_count = sum(1 for v in self.vehicles if v.state == "collision")
        safety_score = max(0.0, 100.0 - (crashed_count * 15.0))
        
        # Response time improvement (mock baseline 35s compared to emergency route history)
        avg_resp_time = np.mean(self.emergency_response_times) if self.emergency_response_times else 20.0
        resp_improvement = max(0.0, ((35.0 - avg_resp_time) / 35.0) * 100.0)
        
        # Congestion reduction (inverse of average speed reduction relative to free flow speed 20.0)
        speeds = [v.speed for v in self.vehicles if v.state != "collision"]
        avg_speed = np.mean(speeds) if speeds else 20.0
        congestion_reduct = min(100.0, max(0.0, (avg_speed / 20.0) * 100.0))
        
        self.db.log_metrics_summary(
            collisions_avoided=self.collisions_avoided_count,
            safety_score=safety_score,
            response_time=resp_improvement,
            congestion=congestion_reduct,
            active_vehicles=active_veh
        )

    # ------------------ Gymnasium Helper APIs ------------------
    def get_leading_vehicle_info(self, ego_id):
        ego = self.get_vehicle(ego_id)
        if not ego:
            return None, None
        return self.find_leading_vehicle(ego)
        
    def get_next_traffic_light_info(self, ego_id):
        ego = self.get_vehicle(ego_id)
        if not ego:
            return None, None
        return self.find_next_traffic_light(ego)

    def check_ego_collision(self, ego_id):
        ego = self.get_vehicle(ego_id)
        if not ego:
            return True
        return ego.state == "collision"

    def check_red_light_running(self, ego_id):
        ego = self.get_vehicle(ego_id)
        if not ego:
            return False
        dist, state = self.find_next_traffic_light(ego)
        # If ego crosses the stop line (i.e. very small distance left) while light is red, flag infraction
        if dist is not None and dist < 5.0 and state == "red" and ego.speed > 5.0:
            return True
        return False

    def is_ego_yielding_to_ambulance(self, ego_id):
        ego = self.get_vehicle(ego_id)
        if not ego:
            return False
        # If yield_multiplier is active, it means they are yielding
        return ego.yield_multiplier < 0.9
