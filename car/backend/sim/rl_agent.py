import os
import threading
from stable_baselines3 import PPO
from gymnasium import spaces
from backend.sim.gym_env import NeuroDriveMultiAgentVecEnv
import logging

logger = logging.getLogger("RLAgent")

class RLAgentManager:
    def __init__(self, simulation_instance, model_dir="models"):
        self.sim = simulation_instance  # Singleton live simulation instance
        self.model_dir = model_dir
        self.model_path = os.path.join(model_dir, "ppo_neurodrive")
        self.model = None
        self.is_training = False
        self.training_progress = {"episodes": 0, "steps": 0, "reward": 0.0, "status": "Idle"}
        
        # Ensure model directory exists
        if not os.path.exists(model_dir):
            os.makedirs(model_dir)
            
        self.load_model()

    def load_model(self):
        """
        Attempts to load a trained model from disk.
        """
        try:
            if os.path.exists(self.model_path + ".zip"):
                self.model = PPO.load(self.model_path)
                logger.info(f"Loaded existing RL model from {self.model_path}")
            else:
                self.model = None
                logger.info("No existing model found. Inference will use a random policy until trained.")
        except Exception as e:
            logger.error(f"Error loading model: {str(e)}")

    def get_action(self, obs):
        """
        Returns the action predicted by the policy. Falls back to random if no policy loaded.
        """
        if self.model is not None:
            # Predict action deterministically
            action, _ = self.model.predict(obs, deterministic=True)
            return int(action)
        else:
            # Safe Gymnasium fallback
            return int(spaces.Discrete(5).sample())

    def start_training(self, total_timesteps=10000, broadcast_callback=None):
        """
        Starts model training on the live simulation in a background thread to prevent blocking.
        """
        if self.is_training:
            logger.warning("Training already in progress.")
            return False
            
        self.is_training = True
        self.training_progress["status"] = "Training Started"
        
        thread = threading.Thread(target=self._run_training, args=(total_timesteps, broadcast_callback))
        thread.daemon = True
        thread.start()
        return True

    def _run_training(self, total_timesteps, broadcast_callback):
        try:
            logger.info("Initializing Live VecEnv for training...")
            # Instantiate custom vectorized environment directly wrapping the live simulation singleton
            env = NeuroDriveMultiAgentVecEnv(simulation_instance=self.sim, num_envs=35)
            env.broadcast_callback = broadcast_callback
            
            # Reset environment
            env.reset()
            
            # Initialize or load existing PPO model
            if os.path.exists(self.model_path + ".zip"):
                self.model = PPO.load(self.model_path, env=env)
                logger.info("Resuming training on existing model...")
            else:
                self.model = PPO("MlpPolicy", env, verbose=0, learning_rate=0.0003, n_steps=512)
                logger.info("Starting training on a new model...")
                
            self.training_progress["status"] = "Running episodes..."
            
            # Start SB3 PPO continuous learning feedback loop
            self.model.learn(total_timesteps=total_timesteps)
            
            # Save the trained checkpoint
            self.model.save(self.model_path)
            self.training_progress["status"] = "Completed Successfully"
            logger.info(f"Model saved to {self.model_path}")
            
        except Exception as e:
            self.training_progress["status"] = f"Failed: {str(e)}"
            logger.error(f"Training failed: {str(e)}")
        finally:
            self.is_training = False
            self.load_model()  # Reload the new model weights for live inference

    def get_status(self):
        """
        Returns the current training progress indicators.
        """
        return {
            "is_training": self.is_training,
            "status": self.training_progress["status"]
        }
