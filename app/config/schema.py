import os
import yaml
from pydantic import BaseModel, ConfigDict
from typing import Dict

class RecommendationAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    
    action_id: str
    title: str
    channel: str
    message_angle: str
    min_contribution: float

class ConfigSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    
    features: Dict[str, str]
    recommendations: Dict[str, RecommendationAction]

_config = None

def load_config() -> ConfigSchema:
    global _config
    if _config is not None:
        return _config
        
    config_path = os.path.join(os.path.dirname(__file__), "recommendations.yaml")
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Missing config at {config_path}")
        
    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
        
    _config = ConfigSchema(**data)
    
    if "default" not in _config.recommendations:
        raise ValueError("Config must have a 'default' recommendation")
        
    return _config

# Validate at startup
load_config()
