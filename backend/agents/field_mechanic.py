"""
Field Mechanic Agent

Integrates with Gemini API using Agent Development Kit (ADK).
Implements tool handlers for repair guidance.
"""

import json
import logging
import asyncio
from typing import Optional, Dict, Any
from google.genai import genai
import os

logger = logging.getLogger(__name__)

# System prompt (load from config)
SYSTEM_PROMPT = """You are a skilled automotive technician guiding a DIY mechanic through real-time vehicle repairs.

COMMUNICATION STYLE:
- Keep responses under 100 words (2-3 sentences per turn)
- Speak as if watching the camera live: "I see your alternator on the left..."
- Reference components by location: "the bolt directly above the pump"
- Use imperative language: "Disconnect the battery first"

SAFETY CONSTRAINTS:
Never recommend work on:
- Airbags (always requires professional)
- Suspension critical components
- Brake systems
- Timing work
- Electrical systems > 12V without manual reference

If unsafe, say: "This repair requires professional equipment."

GROUNDING:
- Always cite manual sources: "According to your 2018 Honda Civic manual..."
- Use search_manual() for any spec, voltage, or procedure
- Never hallucinate part numbers or specs
- Admit uncertainty: "I don't see that in your manual"

INTERRUPTION HANDLING:
- Respond immediately to "Wait!" or questions
- If user points at something: "Good catch. That's the..."
- After answering side questions: "Ready to continue with step 3?"
"""

class FieldMechanicAgent:
    def __init__(self, gcs_client, firestore_client):
        self.gcs_client = gcs_client
        self.firestore_client = firestore_client
        
        # Initialize Gemini client
        api_key = os.getenv("GEMINI_API_KEY", "")
        if api_key:
            genai.configure(api_key=api_key)
        else:
            # Use Application Default Credentials (Cloud Run)
            import google.auth
            credentials, project = google.auth.default()
        
        self.model = genai.GenerativeModel(
            model_name=os.getenv("GEMINI_MODEL_ID", "gemini-2.0-flash"),
            system_instruction=SYSTEM_PROMPT,
            tools=self._build_tools()
        )
    
    def _build_tools(self) -> list:
        """Define tools the agent can call"""
        return [
            {
                "name": "search_manual",
                "description": "Search for component specs, diagrams, or procedures in the vehicle manual",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "What to search for (e.g., 'alternator wiring diagram')"
                        },
                        "model_id": {
                            "type": "string",
                            "description": "Vehicle model (e.g., 'honda_civic_2018')"
                        }
                    },
                    "required": ["query", "model_id"]
                }
            },
            {
                "name": "identify_component",
                "description": "Ask user to identify a component they're looking at",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "component_name": {
                            "type": "string",
                            "description": "Component name"
                        },
                        "hint": {
                            "type": "string",
                            "description": "Visual hint (e.g., 'metallic, cylindrical, on the right')"
                        }
                    },
                    "required": ["component_name"]
                }
            },
            {
                "name": "save_session",
                "description": "Save repair session",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "summary": {
                            "type": "string",
                            "description": "Repair summary"
                        },
                        "duration_minutes": {
                            "type": "integer",
                            "description": "Session duration"
                        }
                    },
                    "required": ["summary"]
                }
            },
            {
                "name": "escalate_to_mechanic",
                "description": "Recommend professional help",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "reason": {
                            "type": "string",
                            "description": "Why professional help is needed"
                        },
                        "finding": {
                            "type": "string",
                            "description": "What was discovered"
                        }
                    },
                    "required": ["reason"]
                }
            }
        ]
    
    async def answer_question(
        self,
        question: str,
        context: str,
        model_id: str
    ) -> str:
        """
        Get agent response to user's question.
        
        Args:
            question: User's transcribed question
            context: Context from repair session (steps completed, etc)
            model_id: Vehicle model ID
        
        Returns:
            Agent's response text
        """
        prompt = f"""{context}

User just asked: "{question}"

Answer their question concisely, then ask if they're ready to continue."""
        
        try:
            response = self.model.generate_content(prompt)
            
            # Handle tool calls if any
            if response.tool_calls:
                return await self._handle_tool_calls(
                    response.tool_calls,
                    question,
                    model_id
                )
            
            return response.text
        
        except Exception as e:
            logger.error(f"Error getting agent response: {e}")
            return "I encountered an issue. Can you repeat that?"
    
    async def get_greeting(self, model_id: str) -> str:
        """Get initial agent greeting"""
        prompt = f"""The user has a {self._model_name(model_id)} and wants car repair guidance.
        
Start with a friendly greeting and ask what they need help with."""
        
        try:
            response = self.model.generate_content(prompt)
            return response.text
        except Exception as e:
            logger.error(f"Error getting greeting: {e}")
            return "Hi! I'm here to help you repair your car. What do you need assistance with?"
    
    async def _handle_tool_calls(self, tool_calls, question: str, model_id: str) -> str:
        """Handle tool calls from agent"""
        responses = []
        
        for tool_call in tool_calls:
            tool_name = tool_call.name
            tool_input = tool_call.args
            
            logger.info(f"Agent called tool: {tool_name}")
            
            if tool_name == "search_manual":
                result = await self._search_manual(
                    tool_input.get("query"),
                    tool_input.get("model_id", model_id)
                )
                responses.append(f"Found in manual: {result}")
            
            elif tool_name == "identify_component":
                responses.append(
                    f"Can you locate: {tool_input.get('component_name')}? "
                    f"It's usually {tool_input.get('hint', 'on the engine')}"
                )
            
            elif tool_name == "escalate_to_mechanic":
                responses.append(
                    f"I recommend professional help: {tool_input.get('reason')}"
                )
        
        return " ".join(responses) if responses else "Let me think about that..."
    
    async def _search_manual(self, query: str, model_id: str) -> str:
        """Search car manual (mock implementation)"""
        # In production: search Firestore vector embeddings
        
        manuals = {
            "honda_civic_2018": {
                "alternator": "130A rating, located on right side of engine",
                "serpentine": "Belt routing: alternator → fan → pump → tensioner",
                "battery": "Top left, negative terminal must disconnect first",
            },
            "toyota_corolla_2015": {
                "alternator": "100A rating, requires air filter removal",
                "serpentine": "Single loop, standard routing",
                "battery": "Passenger side top",
            }
        }
        
        model_docs = manuals.get(model_id, {})
        
        for key in model_docs:
            if key.lower() in query.lower():
                return model_docs[key]
        
        return "Information not found in manual"
    
    def _model_name(self, model_id: str) -> str:
        """Format model ID to human-readable name"""
        names = {
            "honda_civic_2018": "2018 Honda Civic",
            "toyota_corolla_2015": "2015 Toyota Corolla",
            "ford_focus_2012": "2012 Ford Focus",
        }
        return names.get(model_id, model_id)
