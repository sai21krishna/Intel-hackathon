import json
import httpx
import random
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ScenarioManager")

class ScenarioManager:
    def __init__(self, ollama_url="http://localhost:11434/api/generate"):
        self.ollama_url = ollama_url
        self.default_models = ["deepseek-r1:8b", "deepseek-r1", "llama3:8b", "llama3", "qwen"]

    async def generate_scenario(self, custom_prompt=None, model_name="deepseek-r1:8b"):
        """
        Calls local Ollama service to generate a realistic traffic edge case in JSON format.
        """
        prompt = custom_prompt or (
            "Generate a realistic autonomous driving edge case scenario in JSON format. "
            "The JSON must have the following keys: "
            "'weather' (choose one of: 'clear', 'rain', 'fog'), "
            "'traffic' (choose one of: 'low', 'medium', 'high'), "
            "'hazard' (choose one of: 'pedestrian crossing', 'roadblock', 'ambulance approaching', 'signal failure', 'none'), "
            "'difficulty' (choose an integer from 1 to 10), "
            "'description' (a brief one-sentence description of the edge case). "
            "Output ONLY the JSON object, with no formatting, markdown, or explanation text."
        )

        payload = {
            "model": model_name,
            "prompt": prompt,
            "stream": False,
            "format": "json"
        }

        try:
            logger.info(f"Attempting to query Ollama at {self.ollama_url} with model {model_name}")
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(self.ollama_url, json=payload)
                if response.status_code == 200:
                    data = response.json()
                    response_text = data.get("response", "").strip()
                    logger.info(f"Ollama response received: {response_text}")
                    
                    # Sometimes deepseek-r1 adds thinking tags <thought>...</thought>
                    # Let's clean the response text to find the JSON block
                    if "<thought>" in response_text:
                        # Extract everything after the closing tag </thought>
                        parts = response_text.split("</thought>")
                        if len(parts) > 1:
                            response_text = parts[-1].strip()
                            
                    parsed_json = json.loads(response_text)
                    return self.validate_scenario(parsed_json)
                else:
                    logger.warning(f"Ollama returned status code: {response.status_code}")
                    return self.get_fallback_scenario()
        except Exception as e:
            logger.warning(f"Failed to query Ollama ({str(e)}). Generating high-fidelity mock scenario.")
            return self.get_fallback_scenario()

    def validate_scenario(self, data):
        """
        Validates and sanitizes the scenario JSON.
        """
        schema = {
            "weather": data.get("weather", "clear"),
            "traffic": data.get("traffic", "medium"),
            "hazard": data.get("hazard", "none"),
            "difficulty": int(data.get("difficulty", 5)),
            "description": data.get("description", "A standard traffic day.")
        }
        
        # Ensure values are within acceptable bounds
        if schema["weather"] not in ["clear", "rain", "fog"]:
            schema["weather"] = "clear"
        if schema["traffic"] not in ["low", "medium", "high"]:
            schema["traffic"] = "medium"
        if schema["hazard"] not in ["pedestrian crossing", "roadblock", "ambulance approaching", "signal failure", "none"]:
            schema["hazard"] = "none"
        if not (1 <= schema["difficulty"] <= 10):
            schema["difficulty"] = 5
            
        return schema

    def get_fallback_scenario(self):
        """
        Returns a high-fidelity random scenario if Ollama is not reachable.
        """
        scenarios = [
            {
                "weather": "fog",
                "traffic": "high",
                "hazard": "pedestrian crossing",
                "difficulty": 8,
                "description": "Thick fog reduces visibility to 20m as a pedestrian suddenly steps onto a crosswalk."
            },
            {
                "weather": "rain",
                "traffic": "medium",
                "hazard": "roadblock",
                "difficulty": 7,
                "description": "Heavy rainfall causes slick road conditions with an unexpected construction roadblock ahead."
            },
            {
                "weather": "clear",
                "traffic": "high",
                "hazard": "ambulance approaching",
                "difficulty": 6,
                "description": "High traffic density requiring vehicles to coordinate and clear a green lane for an ambulance."
            },
            {
                "weather": "clear",
                "traffic": "high",
                "hazard": "signal failure",
                "difficulty": 8,
                "description": "A busy intersection experiences full signal blackouts, causing vehicles to coordinate manually."
            },
            {
                "weather": "rain",
                "traffic": "low",
                "hazard": "none",
                "difficulty": 3,
                "description": "Wet asphalt under light rain conditions with light traffic."
            }
        ]
        return random.choice(scenarios)
