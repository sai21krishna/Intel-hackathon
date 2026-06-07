import gymnasium as gym
from gymnasium import spaces
import numpy as np
import random
import math
import time
from stable_baselines3.common.vec_env import VecEnv

class NeuroDriveEnv(gym.Env):
    metadata = {"render_modes": ["headless"]}

    def __init__(self, simulation_class=None):
        super(NeuroDriveEnv, self).__init__()
        
        self.simulation_class = simulation_class  # Reference to CitySimulation class to instantiate
        self.sim = None
        self.ego_id = "ego_agent"
        
        # Observation Space (8 elements):
        # 1. Ego speed (normalized by max speed 40.0)
        # 2. Ego lane (0 or 1, normalized to 0.0 or 1.0)
        # 3. Normalized distance to leading vehicle (0.0 to 1.0, where 1.0 is max range 200px)
        # 4. Relative speed of leading vehicle (normalized, -1.0 to 1.0)
        # 5. Distance to next traffic light (normalized, 0.0 to 1.0)
        # 6. Next traffic light status (0.0: Green, 0.5: Yellow, 1.0: Red)
        # 7. Weather status (0.0: Clear, 0.5: Rain, 1.0: Fog)
        # 8. Collision risk warning (0.0: Safe, 1.0: High Risk)
        self.observation_space = spaces.Box(
            low=np.array([0.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float32),
            high=np.array([1.5, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0], dtype=np.float32),
            dtype=np.float32
        )
        
        # Action Space:
        # 0: Brake (Decelerate)
        # 1: Accelerate
        # 2: Move Left (Lane change)
        # 3: Move Right (Lane change)
        # 4: Maintain Speed / Cruise
        self.action_space = spaces.Discrete(5)
        
    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        
        # Create simulation instance if class is provided
        if self.simulation_class:
            self.sim = self.simulation_class(headless=True)
            # Clear and reset simulation settings without spawning background cars first
            self.sim.vehicles.clear()
            self.sim.pedestrians.clear()
            self.sim.weather = "clear"
            self.sim.sim_time = 0.0
            self.sim.collisions_avoided_count = 0
            self.sim.active_alerts.clear()
            self.sim.green_corridor_manager.deactivate_corridor()
            
            # Spawn ego vehicle first
            self.sim.spawn_ego_vehicle(self.ego_id)
            
            # Now spawn background vehicles respecting proximity checks
            for i in range(self.sim.target_vehicle_count):
                self.sim.spawn_random_vehicle(f"car_{i}")
        else:
            raise ValueError("No simulation class provided to Gymnasium environment.")
            
        obs = self._get_observation()
        info = {}
        return obs, info

    def step(self, action):
        if not self.sim:
            raise ValueError("Environment not reset.")
            
        ego = self.sim.get_vehicle(self.ego_id)
        if not ego or ego.state == "collision":
            # If ego is dead or crashed, terminate immediately
            obs = self._get_observation()
            reward = -100.0
            terminated = True
            truncated = False
            return obs, reward, terminated, truncated, {"crashed": True}
            
        # 1. Inject action to Ego vehicle
        # Handle lane change actions
        if action == 2:
            ego.change_lane("left", num_lanes=2)
        elif action == 3:
            ego.change_lane("right", num_lanes=2)
        else:
            # Velocities overrides (Speed adjustments in vehicle.py)
            ego.target_action = action
            
        # 2. Advance simulation
        dt = 0.1  # Gymnasium step interval
        self.sim.step(dt)
        
        # Re-check ego status after simulation step
        ego = self.sim.get_vehicle(self.ego_id)
        if not ego:
            # Ego vehicle finished its route successfully
            obs = np.zeros(8, dtype=np.float32)
            reward = 150.0  # Increased success reward
            terminated = True
            truncated = False
            return obs, reward, terminated, truncated, {"success": True}
            
        # 3. Calculate Observation
        obs = self._get_observation()
        
        # 4. Calculate Reward
        reward = 0.0
        
        # Speed reward: encourage moving forward but not speeding
        normalized_speed = ego.speed / ego.target_speed
        
        # Check if stopped at red light or yielding to ambulance
        dist_sig, sig_state = self.sim.get_next_traffic_light_info(self.ego_id)
        at_red_light = (sig_state == "red" and dist_sig is not None and dist_sig < 40.0)
        is_yielding = self.sim.is_ego_yielding_to_ambulance(self.ego_id)
        
        if 0.1 <= normalized_speed <= 1.1:
            reward += 0.5 * normalized_speed
        elif normalized_speed > 1.1:
            reward -= 0.2  # Penalize speeding
        else:
            if at_red_light or is_yielding:
                reward += 0.2 * (1.0 - normalized_speed)  # Reward stopping safely
            else:
                reward -= 0.5  # Penalize stalling / backing up traffic
            
        # Collision penalty
        if ego.state == "collision" or self.sim.check_ego_collision(self.ego_id):
            reward = -100.0
            terminated = True
            truncated = False
            return obs, reward, terminated, truncated, {"crashed": True}
            
        # Traffic light infraction penalty
        # Check if ego ran a red light
        if self.sim.check_red_light_running(self.ego_id):
            reward -= 15.0
            
        # Yielding to ambulance reward
        if self.sim.is_ego_yielding_to_ambulance(self.ego_id):
            reward += 2.0
            
        # Keep distance from vehicle ahead
        lead_veh, lead_dist = self.sim.get_leading_vehicle_info(self.ego_id)
        if lead_dist is not None:
            if lead_dist < 25.0:  # Too close!
                reward -= 1.5
            elif 25.0 <= lead_dist <= 75.0:
                reward += 0.3  # Safe following distance
                
        # Collision risk penalty (TTC warning)
        if ego.collision_risk > 30.0:
            reward -= 1.0 * (ego.collision_risk / 100.0)
                
        # Lane change weaving penalty
        if action in [2, 3]:
            reward -= 0.5
            
        terminated = False
        truncated = ego.time_in_sim >= 60.0  # Max 60 seconds per episode
        
        return obs, reward, terminated, truncated, {}

    def _get_observation(self):
        if not self.sim:
            return np.zeros(8, dtype=np.float32)
            
        ego = self.sim.get_vehicle(self.ego_id)
        if not ego:
            return np.zeros(8, dtype=np.float32)
            
        # 1. Ego speed (0.0 to 40.0 px/s)
        speed = min(ego.speed / 40.0, 1.5)
        
        # 2. Ego lane (0.0 or 1.0)
        lane = float(ego.current_lane)
        
        # 3. Distance to leading vehicle
        lead_veh, lead_dist = self.sim.get_leading_vehicle_info(self.ego_id)
        norm_lead_dist = min(lead_dist / 200.0, 1.0) if lead_dist is not None else 1.0
        
        # 4. Relative speed of leading vehicle
        rel_speed = 0.0
        if lead_dist is not None and lead_veh is not None:
            rel_speed = max(-1.0, min((lead_veh.speed - ego.speed) / 20.0, 1.0))
            
        # 5. Distance to next traffic light
        dist_sig, sig_state = self.sim.get_next_traffic_light_info(self.ego_id)
        norm_dist_sig = min(dist_sig / 200.0, 1.0) if dist_sig is not None else 1.0
        
        # 6. Next traffic light status
        sig_val = 0.0
        if sig_state == "yellow":
            sig_val = 0.5
        elif sig_state == "red":
            sig_val = 1.0
            
        # 7. Weather
        weather_val = 0.0
        if self.sim.weather == "rain":
            weather_val = 0.5
        elif self.sim.weather == "fog":
            weather_val = 1.0
            
        # 8. TTC risk
        risk_val = min(ego.collision_risk / 100.0, 1.0)
        
        return np.array([speed, lane, norm_lead_dist, rel_speed, norm_dist_sig, sig_val, weather_val, risk_val], dtype=np.float32)


class NeuroDriveMultiAgentVecEnv(VecEnv):
    """
    Vectorized environment that runs 35+ parallel agents on a SINGLE live simulation instance.
    This lets the PPO algorithm train on all vehicles in the simulator simultaneously.
    """
    def __init__(self, simulation_instance, num_envs=35):
        self.sim = simulation_instance
        self.num_envs = num_envs
        self.step_interval = 0.1  # real-time step tick rate
        self.broadcast_callback = None  # Hook for live streaming to front-end WebSockets
        
        obs_space = spaces.Box(
            low=np.array([0.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float32),
            high=np.array([1.5, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0], dtype=np.float32),
            dtype=np.float32
        )
        act_space = spaces.Discrete(5)
        
        super().__init__(num_envs, obs_space, act_space)
        
        # Maps environment indices to active simulation vehicle IDs
        self.env_idx_to_vehicle_id = [None] * num_envs
        self.actions = [4] * num_envs

    def reset(self):
        """
        Resets the entire simulation and populates all 35 vehicle channels.
        """
        self.sim.reset()
        
        for i in range(self.num_envs):
            v_id = f"car_rl_{i}"
            # Clean up duplicates if any
            self.sim.vehicles = [v for v in self.sim.vehicles if v.id != v_id]
            
            # Spawn with safety checks bypassed if needed (force=True) to guarantee all channels are loaded
            v = self.sim.spawn_random_vehicle(v_id, vehicle_type="autonomous", is_rl=True, force=True)
            self.env_idx_to_vehicle_id[i] = v_id
            
        obs_batch = np.zeros((self.num_envs, 8), dtype=np.float32)
        for i in range(self.num_envs):
            v_id = self.env_idx_to_vehicle_id[i]
            v = self.sim.get_vehicle(v_id)
            if v:
                obs_batch[i] = self._get_obs_for_vehicle(v)
            else:
                obs_batch[i] = np.zeros(8, dtype=np.float32)
                
        return obs_batch

    def step_async(self, actions):
        self.actions = actions

    def step_wait(self):
        """
        Steps the simulation forward, processes rewards/resets for all 35 vehicles,
        regulates step tick rate to 10Hz, and streams logs to WebSockets.
        """
        # 1. Apply PPO actions to each corresponding simulation agent
        for i in range(self.num_envs):
            v_id = self.env_idx_to_vehicle_id[i]
            v = self.sim.get_vehicle(v_id)
            if v and v.state != "collision":
                action = self.actions[i]
                if action == 2:
                    v.change_lane("left", num_lanes=2)
                elif action == 3:
                    v.change_lane("right", num_lanes=2)
                else:
                    v.target_action = action

        # 2. Advance the shared simulation instance clock
        start_time = time.time()
        self.sim.step(self.step_interval)
        
        # Tick Rate Regulator: Sleep if necessary to maintain 10Hz simulation rate when broadcasting live
        if self.broadcast_callback is not None:
            elapsed = time.time() - start_time
            sleep_dur = max(0.0, self.step_interval - elapsed)
            if sleep_dur > 0:
                time.sleep(sleep_dur)
            
        # 3. Stream simulation frames live to WebSocket clients
        if self.broadcast_callback:
            self.broadcast_callback()

        # 4. Process observations, rewards, and auto-reset terminations
        obs_batch = np.zeros((self.num_envs, 8), dtype=np.float32)
        rewards = np.zeros(self.num_envs, dtype=np.float32)
        dones = np.zeros(self.num_envs, dtype=bool)
        infos = [{} for _ in range(self.num_envs)]

        for i in range(self.num_envs):
            v_id = self.env_idx_to_vehicle_id[i]
            v = self.sim.get_vehicle(v_id)
            
            # Check if vehicle has completed its route or crashed
            is_crashed = (v is not None and v.state == "collision")
            is_completed = (v is None)

            if is_crashed or is_completed:
                # Flag termination
                dones[i] = True
                rewards[i] = self._calculate_reward_for_vehicle(v, is_crashed, is_completed, self.actions[i])
                
                # Save terminal observation
                final_obs = self._get_obs_for_vehicle(v) if v else np.zeros(8, dtype=np.float32)
                infos[i]["terminal_observation"] = final_obs
                infos[i]["crashed"] = is_crashed
                infos[i]["success"] = is_completed
                
                # Reset Channel: Spawn a replacement vehicle immediately to keep training pipeline full
                new_v_id = f"car_rl_{i}_{int(time.time() * 1000) % 10000}"
                # Delete old collided vehicle if still in sim list
                if v:
                    self.sim.vehicles = [veh for veh in self.sim.vehicles if veh.id != v_id]
                
                # Try to spawn new replacement (respect proximity, fallback to forced if blocked)
                new_v = self.sim.spawn_random_vehicle(new_v_id, vehicle_type="autonomous", is_rl=True, force=False)
                if not new_v:
                    new_v = self.sim.spawn_random_vehicle(new_v_id, vehicle_type="autonomous", is_rl=True, force=True)
                    
                self.env_idx_to_vehicle_id[i] = new_v_id
                obs_batch[i] = self._get_obs_for_vehicle(new_v) if new_v else np.zeros(8, dtype=np.float32)
            else:
                # Standard step update
                dones[i] = False
                rewards[i] = self._calculate_reward_for_vehicle(v, False, False, self.actions[i])
                obs_batch[i] = self._get_obs_for_vehicle(v)
                
        return obs_batch, rewards, dones, infos

    def close(self):
        pass

    def get_attr(self, attr_name, indices=None):
        return [getattr(self.sim, attr_name, None)] * self.num_envs

    def set_attr(self, attr_name, value, indices=None):
        setattr(self.sim, attr_name, value)

    def env_method(self, method_name, *method_args, indices=None, **method_kwargs):
        method = getattr(self.sim, method_name)
        return [method(*method_args, **method_kwargs)] * self.num_envs

    def env_is_wrapped(self, wrapper_class, indices=None):
        return [False] * self.num_envs

    def _get_obs_for_vehicle(self, v):
        if not v:
            return np.zeros(8, dtype=np.float32)
        # 1. Speed (0.0 to 40.0 px/s)
        speed = min(v.speed / 40.0, 1.5)
        # 2. Lane (0.0 or 1.0)
        lane = float(v.current_lane)
        # 3. Distance to leading vehicle
        lead_veh, lead_dist = self.sim.find_leading_vehicle(v)
        norm_lead_dist = min(lead_dist / 200.0, 1.0) if lead_dist is not None else 1.0
        # 4. Relative speed of leading vehicle
        rel_speed = 0.0
        if lead_dist is not None and lead_veh is not None:
            rel_speed = max(-1.0, min((lead_veh.speed - v.speed) / 20.0, 1.0))
        # 5. Distance to next traffic light
        dist_sig, sig_state = self.sim.find_next_traffic_light(v)
        norm_dist_sig = min(dist_sig / 200.0, 1.0) if dist_sig is not None else 1.0
        # 6. Next traffic light status
        sig_val = 0.0
        if sig_state == "yellow":
            sig_val = 0.5
        elif sig_state == "red":
            sig_val = 1.0
        # 7. Weather
        weather_val = 0.0
        if self.sim.weather == "rain":
            weather_val = 0.5
        elif self.sim.weather == "fog":
            weather_val = 1.0
        # 8. TTC risk
        risk_val = min(v.collision_risk / 100.0, 1.0)
        return np.array([speed, lane, norm_lead_dist, rel_speed, norm_dist_sig, sig_val, weather_val, risk_val], dtype=np.float32)

    def _calculate_reward_for_vehicle(self, v, was_collision, was_success, action):
        if was_collision:
            return -100.0
        if was_success:
            return 150.0  # Increased success reward
        if not v:
            return 0.0
            
        reward = 0.0
        
        # Speed reward: encourage moving forward but not speeding
        normalized_speed = v.speed / v.target_speed
        
        # Check if stopped at red light or yielding to ambulance
        dist_sig, sig_state = self.sim.find_next_traffic_light(v)
        at_red_light = (sig_state == "red" and dist_sig is not None and dist_sig < 40.0)
        is_yielding = self.sim.is_ego_yielding_to_ambulance(v.id)
        
        if 0.1 <= normalized_speed <= 1.1:
            reward += 0.5 * normalized_speed
        elif normalized_speed > 1.1:
            reward -= 0.2  # Penalize speeding
        else:
            if at_red_light or is_yielding:
                reward += 0.2 * (1.0 - normalized_speed)  # Reward stopping safely
            else:
                reward -= 0.5  # Penalize stalling / backing up traffic
            
        # Traffic light infraction penalty
        if self.sim.check_red_light_running(v.id):
            reward -= 15.0
            
        # Yielding to ambulance reward
        if self.sim.is_ego_yielding_to_ambulance(v.id):
            reward += 2.0
            
        # Keep distance from vehicle ahead
        lead_veh, lead_dist = self.sim.find_leading_vehicle(v)
        if lead_dist is not None:
            if lead_dist < 25.0:  # Too close!
                reward -= 1.5
            elif 25.0 <= lead_dist <= 75.0:
                reward += 0.3  # Safe following distance
                
        # Collision risk penalty (TTC warning)
        if v.collision_risk > 30.0:
            reward -= 1.0 * (v.collision_risk / 100.0)
                
        # Lane change weaving penalty
        if action in [2, 3]:
            reward -= 0.5
            
        return reward
