import os
import sys
import numpy as np
from stable_baselines3 import PPO

# Add project root directory to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.sim.gym_env import NeuroDriveEnv
from backend.sim.city_simulation import CitySimulation

def main():
    model_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "ppo_neurodrive.zip")
    
    if not os.path.exists(model_path):
        print(f"Error: Model file not found at {model_path}")
        sys.exit(1)
        
    print("Loading model...")
    model = PPO.load(model_path)
    
    print("Initializing environment...")
    env = NeuroDriveEnv(simulation_class=CitySimulation)
    
    num_episodes = 100
    successes = 0
    collisions = 0
    timeouts = 0
    total_rewards = []
    
    print(f"Evaluating model for {num_episodes} episodes...")
    for episode in range(num_episodes):
        obs, info = env.reset()
        done = False
        episode_reward = 0.0
        
        while not done:
            action, _ = model.predict(obs, deterministic=True)
            obs, reward, terminated, truncated, info = env.step(action)
            episode_reward += reward
            done = terminated or truncated
            
        total_rewards.append(episode_reward)
        
        if info.get("success"):
            successes += 1
        elif info.get("crashed"):
            collisions += 1
        else:
            timeouts += 1
            
        if (episode + 1) % 10 == 0:
            print(f"Completed {episode + 1}/{num_episodes} episodes...")
            
    success_rate = (successes / num_episodes) * 100
    collision_rate = (collisions / num_episodes) * 100
    timeout_rate = (timeouts / num_episodes) * 100
    avg_reward = np.mean(total_rewards)
    
    print("\n" + "="*40)
    print("EVALUATION RESULTS")
    print("="*40)
    print(f"Total Episodes:  {num_episodes}")
    print(f"Success Rate:    {success_rate:.2f}% ({successes}/{num_episodes})")
    print(f"Collision Rate:  {collision_rate:.2f}% ({collisions}/{num_episodes})")
    print(f"Timeout Rate:    {timeout_rate:.2f}% ({timeouts}/{num_episodes})")
    print(f"Average Reward:  {avg_reward:.2f}")
    print("="*40)

if __name__ == "__main__":
    main()
