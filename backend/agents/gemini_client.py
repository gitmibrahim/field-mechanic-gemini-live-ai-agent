"""
Gemini Multimodal Live API Client
Handles real-time streaming to Gemini 2.0 Flash
"""

import os
import json
import logging
import asyncio
from typing import List, Dict, Any, Optional
import google.generativeai as genai


logger = logging.getLogger(__name__)

class GeminiLiveClient:
    """Client for Gemini Multimodal Live API"""
    
    def __init__(self, model_id: str, project_id: str, region: str):
        self.model_id = model_id
        self.project_id = project_id
        self.region = region
        
        # Initialize Gemini API — prefer GEMINI_API_KEY, fall back to GOOGLE_API_KEY
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
        genai.configure(api_key=api_key)
        
        self.model = genai.GenerativeModel(model_id)
        self.paused = False
    
    async def generate_response(
        self,
        system_context: str,
        user_message: str,
        conversation_history: List[Dict[str, str]] = None,
        image_data: Optional[str] = None
    ) -> str:
        """
        Generate response from Gemini
        
        Args:
            system_context: System prompt + car-specific context
            user_message: User's question or request
            conversation_history: List of {role, content} messages
        
        Returns:
            Agent's response (text)
        """
        try:
            if conversation_history is None:
                conversation_history = []
            
            # Build messages for API call
            messages = []
            
            # Add conversation history (last 10 messages to keep context bounded)
            for msg in conversation_history[-10:]:
                role = "user" if msg.get("role") == "user" else "model"
                messages.append({
                    "role": role,
                    "parts": [{"text": msg.get("content", "")}]
                })
            
            # Add current user message
            user_parts: List[Any] = [{"text": user_message}]
            
            if isinstance(image_data, str):
                import base64
                encoded_data = image_data.split(",")[1] if "," in image_data else image_data
                user_parts.append({
                    "mime_type": "image/jpeg",
                    "data": base64.b64decode(encoded_data)
                })
                
            messages.append({
                "role": "user",
                "parts": user_parts
            })
            
            # system_instruction must be in the GenerativeModel constructor, not generate_content()
            # Create a per-call model with the correct system prompt
            def _call():
                model = genai.GenerativeModel(
                    self.model_id,
                    system_instruction=system_context,
                )
                return model.generate_content(
                    contents=messages,
                    generation_config={
                        "temperature": 0.7,
                        "top_p": 0.9,
                    },
                    safety_settings=[
                        {
                            "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
                            "threshold": "BLOCK_ONLY_HIGH"
                        }
                    ]
                )
            response = await asyncio.to_thread(_call)
            
            if response.text:
                # Truncate to ~100 words for conciseness
                words = response.text.split()
                if len(words) > 100:
                    response_text = " ".join(words[:100]) + "..."
                else:
                    response_text = response.text
                
                return response_text
            else:
                logger.warning("Empty response from Gemini")
                return "Let me reconsider. Can you provide more detail about what you see?"
        
        except Exception as e:
            logger.error(f"Error generating Gemini response: {type(e).__name__}: {e}", exc_info=True)
            return "I'm having trouble connecting to the assistant. Please try again."
    
    async def stream_response(
        self,
        system_context: str,
        user_message: str,
        conversation_history: List[Dict[str, str]] = None
    ):
        """
        Stream response from Gemini (for real-time UX)
        
        Yields chunks of text as they arrive
        """
        try:
            if conversation_history is None:
                conversation_history = []
            
            messages = []
            for msg in conversation_history[-10:]:
                role = "user" if msg.get("role") == "user" else "model"
                messages.append({
                    "role": role,
                    "parts": [{"text": msg.get("content", "")}]
                })
            
            messages.append({
                "role": "user",
                "parts": [{"text": user_message}]
            })
            
            # system_instruction must be in the GenerativeModel constructor
            model = genai.GenerativeModel(
                self.model_id,
                system_instruction=system_context,
            )
            response = model.generate_content(
                contents=messages,
                generation_config={"temperature": 0.7},
                stream=True
            )
            
            for chunk in response:
                if chunk.text and not self.paused:
                    yield chunk.text
        
        except Exception as e:
            logger.error(f"Error streaming Gemini response: {e}")
            yield "Error generating response. Please try again."
    
    def pause(self):
        """Pause agent (for interruption handling)"""
        self.paused = True
        logger.info("Agent paused")
    
    def resume(self):
        """Resume agent"""
        self.paused = False
        logger.info("Agent resumed")
    
    async def close(self):
        """Close connection"""
        pass

