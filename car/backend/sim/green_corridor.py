import networkx as nx
import math
import logging

logger = logging.getLogger("GreenCorridor")

class GreenCorridorManager:
    def __init__(self, road_network):
        self.network = road_network  # Reference to RoadNetwork
        self.ambulance = None
        self.active_route = []       # List of node IDs representing the route
        self.active_edges = []       # List of edge IDs in the route

    def activate_corridor(self, ambulance):
        """
        Calculates the ambulance route and locks the traffic lights on its path.
        """
        self.ambulance = ambulance
        source = ambulance.route[0] if ambulance.route else None
        
        if not source:
            return
            
        self.active_route = []
        self.active_edges = ambulance.route
        
        # Build route nodes
        for edge_id in self.active_edges:
            parts = edge_id.split("_to_")
            if len(parts) == 2:
                u, v = parts[0], parts[1]
                if not self.active_route:
                    self.active_route.append(u)
                self.active_route.append(v)
                
        logger.info(f"Green corridor activated for Ambulance. Route edges: {self.active_edges}")
        self.override_signals()

    def update(self, vehicles, dt):
        """
        Manages traffic light states and clears traffic in front of the ambulance.
        """
        if not self.ambulance or self.ambulance.state == "collision":
            self.deactivate_corridor()
            return
            
        # Re-apply overrides in case states change
        self.override_signals()
        
        # Clear vehicles in front of the ambulance
        amb_edge = self.ambulance.current_edge
        amb_lane = self.ambulance.current_lane
        amb_s = self.ambulance.position_s
        
        for v in vehicles:
            if v.id == self.ambulance.id:
                continue
                
            # If the vehicle is on the same edge and lane as the ambulance
            if v.current_edge == amb_edge and v.current_lane == amb_lane:
                # Is it in front of the ambulance?
                dist_ahead = v.position_s - amb_s
                if 0 < dist_ahead < 180.0:
                    # Clear path!
                    # 1. Try to change lane to the right (lane 1) if they are in lane 0
                    if v.current_lane == 0:
                        # Check if lane 1 is clear
                        lane_change_successful = v.change_lane("right", num_lanes=2)
                        if not lane_change_successful:
                            # Pull to the side (simulate emergency yielding by shifting offset and slowing down)
                            v.lane_offset = 8.0  # Shift right
                            v.yield_multiplier = 0.4
                    # 2. Try to change lane to the left (lane 0) if they are in lane 1
                    elif v.current_lane == 1:
                        lane_change_successful = v.change_lane("left", num_lanes=2)
                        if not lane_change_successful:
                            # Pull to the side
                            v.lane_offset = -8.0  # Shift left
                            v.yield_multiplier = 0.4
                elif dist_ahead < 0 and abs(dist_ahead) < 50.0:
                    # Ambulance has passed, reset yield offset and speed
                    v.lane_offset = 0.0
                    v.yield_multiplier = 1.0
            else:
                # If on a different edge/lane but previously yielded, restore
                if v.yield_multiplier < 1.0:
                    v.lane_offset = 0.0
                    v.yield_multiplier = 1.0

    def override_signals(self):
        """
        Locks traffic signals on the ambulance route to GREEN.
        """
        # Clear existing overrides on all junctions first
        for j_id, junction in self.network.junctions.items():
            junction.clear_overrides()
            
        if not self.ambulance:
            return
            
        # Find which edge the ambulance is currently on, and look ahead in its route
        try:
            curr_idx = self.active_edges.index(self.ambulance.current_edge)
        except ValueError:
            curr_idx = 0
            
        # Look ahead 2 intersections
        lookahead_edges = self.active_edges[curr_idx:curr_idx + 3]
        
        for edge_id in lookahead_edges:
            parts = edge_id.split("_to_")
            if len(parts) == 2:
                u, v = parts[0], parts[1]
                # If target node 'v' is a junction, set override
                if v in self.network.junctions:
                    junction = self.network.junctions[v]
                    # Set this specific incoming road to green, and rest to red
                    junction.set_override(edge_id, "green")

    def deactivate_corridor(self):
        """
        Resets all junctions to normal timing cycles.
        """
        for j_id, junction in self.network.junctions.items():
            junction.clear_overrides()
        self.ambulance = None
        self.active_route = []
        self.active_edges = []
        logger.info("Green corridor deactivated.")
