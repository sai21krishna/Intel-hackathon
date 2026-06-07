import os
import sys
from stable_baselines3 import PPO

# Add project root directory to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.sim.gym_env import NeuroDriveMultiAgentVecEnv
from backend.sim.city_simulation import CitySimulation

def main():
    model_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models")
    model_path = os.path.join(model_dir, "ppo_neurodrive")
    
    if not os.path.exists(model_dir):
        os.makedirs(model_dir)
        
    print("Initializing environment...")
    sim = CitySimulation()
    env = NeuroDriveMultiAgentVecEnv(simulation_instance=sim, num_envs=35)
    env.reset()
    
    if os.path.exists(model_path + ".zip"):
        print(f"Loading existing model from {model_path}.zip to resume training...")
        model = PPO.load(model_path + ".zip", env=env, device="cpu")
    else:
        print("Creating a new PPO model...")
        model = PPO(
            "MlpPolicy",
            env,
            verbose=1,
            learning_rate=0.0003,
            n_steps=512,
            batch_size=64,
            n_epochs=10,
            gamma=0.99,
            gae_lambda=0.95,
            clip_range=0.2,
            ent_coef=0.01,
            device="cpu"
        )
        
    total_timesteps = 350000
    print(f"Starting training for {total_timesteps} steps...")
    
    try:
        model.learn(total_timesteps=total_timesteps)
        model.save(model_path)
        print(f"Training completed successfully! Saved model to {model_path}.zip")
    except KeyboardInterrupt:
        print("Training interrupted. Saving current checkpoint...")
        model.save(model_path)
        print(f"Checkpoint saved to {model_path}.zip")

if __name__ == "__main__":
    main()
