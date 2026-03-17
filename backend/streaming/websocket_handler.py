"""
WebSocket Handler

Manages real-time communication:
- Receive video frames from client
- Send agent responses
- Detect user interruptions (VAD)
- Route messages to Gemini Live API
"""

import json
import logging
from fastapi import WebSocket
import asyncio

logger = logging.getLogger(__name__)

class WebSocketHandler:
    def __init__(self, websocket: WebSocket, session, agent, vad_detector):
        self.websocket = websocket
        self.session = session
        self.agent = agent
        self.vad_detector = vad_detector
        self.gemini_stream = None
    
    async def run(self):
        """Main WebSocket event loop"""
        await self.websocket.accept()
        
        # Send initial state
        await self.send_message({
            "type": "session_ready",
            "session_id": self.session.session_id,
            "model_id": self.session.model_id
        })
        
        # Start initial agent greeting
        await self.send_initial_greeting()
        
        # Listen for incoming messages
        while True:
            try:
                data = await self.websocket.receive_text()
                message = json.loads(data)
                
                await self.handle_message(message)
            except json.JSONDecodeError:
                logger.error("Invalid JSON received")
            except Exception as e:
                logger.error(f"Error handling message: {e}")
                raise
    
    async def handle_message(self, message: dict):
        """Route incoming message based on type"""
        msg_type = message.get("type")
        
        if msg_type == "video_frame":
            await self.handle_video_frame(message)
        elif msg_type == "audio_chunk":
            await self.handle_audio_chunk(message)
        elif msg_type == "vad_detected":
            await self.handle_vad_detected(message)
        elif msg_type == "transcript":
            await self.handle_user_transcript(message)
        else:
            logger.warning(f"Unknown message type: {msg_type}")
    
    async def handle_video_frame(self, message: dict):
        """Process incoming video frame"""
        # In real implementation:
        # - Decode base64 frame
        # - Send to Gemini Live API
        # - Get vision analysis + agent response
        pass
    
    async def handle_audio_chunk(self, message: dict):
        """Process incoming audio chunk"""
        # Forward to Cloud Speech-to-Text for VAD
        pass
    
    async def handle_vad_detected(self, message: dict):
        """User started speaking"""
        logger.info(f"VAD detected in session {self.session.session_id}")
        
        # Transition state machine
        self.session.on_vad_speech_detected()
        
        # Pause agent (if speaking)
        if self.gemini_stream:
            await self.gemini_stream.pause()
        
        # Notify client
        await self.send_message({
            "type": "agent_paused",
            "state": self.session.state.value
        })
    
    async def handle_user_transcript(self, message: dict):
        """Process user's transcribed speech"""
        transcript = message.get("transcript")
        
        logger.info(f"User transcript: {transcript}")
        
        # Update session state
        self.session.on_user_transcribed(transcript)
        
        # Get agent response
        agent_response = await self.agent.answer_question(
            question=transcript,
            context=self.session.get_context_for_agent(),
            model_id=self.session.model_id
        )
        
        # Add to conversation history
        self.session.add_agent_message(agent_response)
        
        # Send response to client
        await self.send_message({
            "type": "agent_response",
            "content": agent_response
        })
        
        # Resume agent guidance
        self.session.resume_agent_guidance()
    
    async def send_initial_greeting(self):
        """Send initial agent greeting"""
        greeting = await self.agent.get_greeting(
            model_id=self.session.model_id
        )
        
        self.session.add_agent_message(greeting)
        
        await self.send_message({
            "type": "agent_response",
            "content": greeting
        })
        
        self.session.transition_to(self.session.State.AGENT_SPEAKING)
    
    async def send_message(self, message: dict):
        """Send message to client"""
        try:
            await self.websocket.send_text(json.dumps(message))
        except Exception as e:
            logger.error(f"Error sending message: {e}")
