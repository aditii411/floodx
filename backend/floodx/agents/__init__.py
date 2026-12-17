"""
FloodX agents package.

All 7 specialised agents plus the BaseAgent ABC.
Agents never import each other — they communicate exclusively via the EventBus.
"""

from floodx.agents.alert import AlertAgent
from floodx.agents.base import BaseAgent
from floodx.agents.disease import DiseaseRiskAgent
from floodx.agents.glof import GLOFAgent
from floodx.agents.predict import FloodPredictAgent
from floodx.agents.resource import ResourceAgent
from floodx.agents.sentinel import SentinelAgent
from floodx.agents.urban import UrbanRiskAgent

__all__ = [
    "BaseAgent",
    "SentinelAgent",
    "GLOFAgent",
    "FloodPredictAgent",
    "UrbanRiskAgent",
    "AlertAgent",
    "ResourceAgent",
    "DiseaseRiskAgent",
]
