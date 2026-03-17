"""
Field Mechanic Backend - FastAPI + Gemini Multimodal Live API
Production-ready entry point for Cloud Run
"""

import os
from dotenv import load_dotenv
load_dotenv()  # Load .env before any os.getenv() calls
import json
import logging
import asyncio
from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from pydantic import BaseModel

from state_machine import RepairSession, State
from agents.gemini_client import GeminiLiveClient
from streaming.vad_detector import VADDetector
from storage.storage import FirestoreClient, GCSClient
from storage.manual_retriever import ManualRetriever

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Field Mechanic Backend",
    version="1.0.0",
    description="Real-time car repair guidance using Gemini Multimodal Live API"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:8080",
        "https://field-mechanic-backend-7njrah3joq-uc.a.run.app",
        "https://*.run.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize clients
gcp_project_id = os.getenv("GCP_PROJECT_ID")
gcp_region = os.getenv("GCP_REGION", "us-central1")
firestore_db = os.getenv("FIRESTORE_DB_ID", "repair-sessions")
gcs_bucket = os.getenv("GCS_BUCKET_NAME")

firestore_client = FirestoreClient(gcp_project_id, firestore_db)
gcs_client = GCSClient(gcp_project_id, gcs_bucket)
manual_retriever = ManualRetriever(firestore_client, gcs_client)
vad_detector = VADDetector()

# Global session manager
active_sessions = {}

@app.get("/health")
async def health_check():
    """Health check endpoint for Cloud Run"""
    return JSONResponse({
        "status": "ok",
        "service": "field-mechanic-backend",
        "version": "1.0.0",
        "region": gcp_region,
        "firestore_db": firestore_db,
        "gcs_bucket": gcs_bucket
    })

class StartRepairRequest(BaseModel):
    model_id: str
    user_id: str

@app.post("/session/start")
async def start_repair(request: StartRepairRequest):
    """Initialize a new repair session"""
    model_id = request.model_id
    user_id = request.user_id
    try:
        session_id = f"{user_id}_{int(asyncio.get_event_loop().time())}"
        
        session = RepairSession(
            session_id=session_id,
            model_id=model_id,
            user_id=user_id
        )
        
        active_sessions[session_id] = {
            "session": session,
            "gemini_client": None,
            "vad_detector": vad_detector
        }
        
        logger.info(f"Started repair session {session_id} for {model_id}")
        
        return JSONResponse({
            "session_id": session_id,
            "model_id": model_id,
            "status": "ready"
        })
    except Exception as e:
        logger.error(f"Error starting session: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.websocket("/repair/stream")
async def websocket_repair_stream(websocket: WebSocket):
    """
    WebSocket endpoint for real-time repair guidance
    
    Client sends:
    - Initial message with session_id
    - Audio frames (16kHz PCM, mono)
    - Optional: VAD signal, interruption events
    
    Server sends:
    - Agent responses (text + audio)
    - State updates
    - Error messages
    """
    await websocket.accept()
    
    session_id = None
    session_data = None
    gemini_client = None
    
    try:
        # Wait for initial session message
        init_msg = await websocket.receive_json()
        session_id = init_msg.get("session_id")
        
        if session_id not in active_sessions:
            await websocket.send_json({"error": "Session not found"})
            await websocket.close()
            return
        
        session_data = active_sessions[session_id]
        session = session_data["session"]
        
        logger.info(f"WebSocket connected for session {session_id}")
        
        # Initialize Gemini client for this session
        gemini_client = GeminiLiveClient(
            model_id=os.getenv("GEMINI_MODEL_ID", "gemini-2.5-flash"),
            project_id=gcp_project_id,
            region=gcp_region
        )
        session_data["gemini_client"] = gemini_client
        
        # Start repair guidance
        session.transition_to(State.AGENT_SPEAKING)
        
        # Get initial guidance
        initial_guidance = await get_agent_guidance(
            session,
            gemini_client,
            f"A user is starting a repair session for their {session.model_id}. Briefly introduce yourself and ask how you can help them with their car today."
        )
        
        await websocket.send_json({
            "type": "agent_message",
            "content": initial_guidance,
            "state": session.state.value
        })
        
        # Main WebSocket loop
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            msg_type = msg.get("type")
            
            # Handle VAD detection
            if msg_type == "vad_detected":
                if session.state == State.AGENT_SPEAKING:
                    session.transition_to(State.INTERRUPTION_DETECTED)
                    await websocket.send_json({
                        "type": "state_change",
                        "state": State.INTERRUPTION_DETECTED.value,
                        "message": "Agent paused, listening..."
                    })
            
            # Handle incoming camera frames
            elif msg_type == "camera_frame":
                session.latest_frame = msg.get("image")
            
            # Handle user transcription
            elif msg_type == "user_transcribed":
                transcript = msg.get("content")
                session.on_user_transcribed(transcript)
                
                # Get agent response to interruption
                response = await get_agent_guidance(
                    session,
                    gemini_client,
                    f"User asked: {transcript}\n\nContext: {session.get_context_for_agent()}\n\nAnswer their question, then ask if they're ready to continue."
                )
                
                session.add_agent_message(response)
                
                await websocket.send_json({
                    "type": "agent_message",
                    "content": response,
                    "state": State.WAITING_FOR_USER_INPUT.value
                })
                
                # Resume guidance
                session.resume_agent_guidance()
                await websocket.send_json({
                    "type": "state_change",
                    "state": State.AGENT_SPEAKING.value,
                    "message": "Resuming guidance..."
                })
            
            # Handle user continuing repair
            elif msg_type == "continue_repair":
                response = await get_agent_guidance(
                    session,
                    gemini_client,
                    session.get_context_for_agent()
                )
                session.add_agent_message(response)
                
                await websocket.send_json({
                    "type": "agent_message",
                    "content": response,
                    "state": session.state.value
                })
            
            # Handle component identification
            elif msg_type == "component_identified":
                comp_name = msg.get("component")
                comp_location = msg.get("location")
                session.identify_component(comp_name, comp_location)
                
                response = f"Great! I've noted that the {comp_name} is {comp_location}."
                session.add_agent_message(response)
                
                await websocket.send_json({
                    "type": "agent_message",
                    "content": response,
                    "state": session.state.value
                })
            
            # Handle step completion
            elif msg_type == "step_complete":
                step_num = msg.get("step_num")
                session.mark_step_complete(step_num)
                
                response = await get_agent_guidance(
                    session,
                    gemini_client,
                    f"Step {step_num} complete. {session.get_context_for_agent()}"
                )
                session.add_agent_message(response)
                
                await websocket.send_json({
                    "type": "agent_message",
                    "content": response,
                    "state": session.state.value
                })
            
            # Handle repair completion
            elif msg_type == "repair_complete":
                summary = msg.get("summary", "Repair completed successfully")
                duration = msg.get("duration_minutes", 0)
                
                session.transition_to(State.COMPLETED)
                
                # Save session to Firestore
                checkpoint = session.to_checkpoint_dict()
                await firestore_client.save_checkpoint(session_id, checkpoint)
                
                logger.info(f"Session {session_id} completed and saved to Firestore")
                
                await websocket.send_json({
                    "type": "session_saved",
                    "session_id": session_id,
                    "summary": summary,
                    "duration_minutes": duration
                })
                
                await websocket.close()
                break
    
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        try:
            await websocket.send_json({"error": str(e)})
        except:
            pass
    
    finally:
        if session_id and session_id in active_sessions:
            active_sessions.pop(session_id, None)
        if gemini_client:
            await gemini_client.close()
        logger.info(f"WebSocket closed for session {session_id}")

async def get_agent_guidance(
    session: RepairSession,
    gemini_client: GeminiLiveClient,
    prompt: str
) -> str:
    """Get guidance from Gemini agent"""
    try:
        # Prepare context for agent
        context = f"""
You are an expert car mechanic guiding DIY repair on a {session.model_id}.
Steps completed: {', '.join(map(str, session.steps_completed))}
Current step: {session.current_step}
Identified components: {', '.join([f"{k} ({v})" for k, v in session.identified_components.items()])}

Keep your responses VERY short: 1 or 2 sentences maximum. Be specific and actionable.
Reference the owner's manual when giving specs or procedures.
"""
        
        response = await gemini_client.generate_response(
            system_context=context,
            user_message=prompt,
            conversation_history=session.conversation_history,
            image_data=session.latest_frame
        )
        
        return response
    
    except Exception as e:
        logger.error(f"Error getting agent guidance: {e}")
        raise

@app.post("/session/{session_id}/checkpoint")
async def save_checkpoint(session_id: str):
    """Manually save session checkpoint"""
    try:
        if session_id not in active_sessions:
            raise HTTPException(status_code=404, detail="Session not found")
        
        session = active_sessions[session_id]["session"]
        checkpoint = session.to_checkpoint_dict()
        
        await firestore_client.save_checkpoint(session_id, checkpoint)
        
        logger.info(f"Checkpoint saved for session {session_id}")
        
        return JSONResponse({
            "session_id": session_id,
            "status": "checkpoint_saved"
        })
    
    except Exception as e:
        logger.error(f"Error saving checkpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        log_level="info"
    )
