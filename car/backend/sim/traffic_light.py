import math

class TrafficLightJunction:
    def __init__(self, junction_id, green_duration=12.0, yellow_duration=3.0):
        self.id = junction_id
        
        # Cycle durations
        self.green_duration = green_duration
        self.yellow_duration = yellow_duration
        self.total_cycle = (green_duration + yellow_duration) * 2
        
        # State: 0 = NS Green, 1 = NS Yellow, 2 = EW Green, 3 = EW Yellow
        self.state = 0
        self.timer = 0.0
        
        # Override state for emergency green corridors
        # Maps edge_id to forced color, e.g. {"J_1_1_J_1_2": "green"}
        self.overrides = {}
        
    def update(self, dt):
        """
        Advances the traffic light timer and handles cycle transitions.
        """
        if self.overrides:
            # Under emergency override, we suspend normal timer progression
            return
            
        self.timer += dt
        if self.timer >= self.total_cycle:
            self.timer = 0.0
            
        # Determine state based on timer
        t1 = self.green_duration
        t2 = t1 + self.yellow_duration
        t3 = t2 + self.green_duration
        
        if self.timer < t1:
            self.state = 0  # NS Green
        elif self.timer < t2:
            self.state = 1  # NS Yellow
        elif self.timer < t3:
            self.state = 2  # EW Green
        else:
            self.state = 3  # EW Yellow

    def get_signal_state(self, incoming_edge_id, incoming_direction):
        """
        Returns "green", "yellow", or "red" for a given incoming edge.
        incoming_direction: "N", "S", "E", or "W" (where the road comes from)
        """
        # Check for emergency overrides first
        if incoming_edge_id in self.overrides:
            return self.overrides[incoming_edge_id]
            
        # If any override is active at this junction, default other lanes to red
        if self.overrides:
            return "red"
            
        # Normal operation
        is_north_south = (incoming_direction in ["N", "S"])
        
        if self.state == 0:  # NS Green
            return "green" if is_north_south else "red"
        elif self.state == 1:  # NS Yellow
            return "yellow" if is_north_south else "red"
        elif self.state == 2:  # EW Green
            return "red" if is_north_south else "green"
        elif self.state == 3:  # EW Yellow
            return "red" if is_north_south else "yellow"
            
        return "red"
        
    def set_override(self, edge_id, state):
        """
        Overrides a specific incoming edge to a state (e.g. 'green' or 'red').
        """
        self.overrides[edge_id] = state
        
    def clear_overrides(self):
        """
        Clears all emergency overrides, returning control to the clock cycle.
        """
        self.overrides.clear()
