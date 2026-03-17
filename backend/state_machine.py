"""
Repair Session State Machine

Handles:
- Agent guidance (streaming responses from Gemini)
- User interruptions (VAD detection + speech transcription)
- Context preservation across interruptions
- Session checkpointing to Firestore
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime

class State(Enum):
    """Repair session state machine states"""
    IDLE = "idle"
    AGENT_SPEAKING = "agent_speaking"
    INTERRUPTION_DETECTED = "interruption_detected"
    WAITING_FOR_USER_INPUT = "waiting_for_user_input"
    COMPLETED = "completed"

@dataclass
class RepairSession:
    """Manages state for a single repair session"""
    
    session_id: str
    model_id: str
    user_id: str
    
    state: State = State.IDLE
    current_step: int = 0
    steps_completed: List[int] = field(default_factory=list)
    identified_components: Dict[str, str] = field(default_factory=dict)
    conversation_history: List[Dict[str, str]] = field(default_factory=list)
    latest_frame: Optional[str] = None
    
    start_time: datetime = field(default_factory=datetime.utcnow)
    
    def transition_to(self, new_state: State) -> None:
        """State transition with validation"""
        valid_transitions = {
            State.IDLE: [State.AGENT_SPEAKING, State.WAITING_FOR_USER_INPUT, State.INTERRUPTION_DETECTED],
            State.AGENT_SPEAKING: [State.INTERRUPTION_DETECTED, State.WAITING_FOR_USER_INPUT, State.COMPLETED, State.IDLE],
            State.INTERRUPTION_DETECTED: [State.WAITING_FOR_USER_INPUT, State.IDLE],
            State.WAITING_FOR_USER_INPUT: [State.AGENT_SPEAKING, State.IDLE],
            State.COMPLETED: [State.IDLE],
        }
        
        if new_state not in valid_transitions.get(self.state, []):
            raise ValueError(f"Invalid transition: {self.state.value} -> {new_state.value}")
        
        self.state = new_state
    
    def on_vad_speech_detected(self) -> None:
        """Called when VAD detects user speech"""
        if self.state == State.AGENT_SPEAKING:
            self.transition_to(State.INTERRUPTION_DETECTED)
    
    def on_user_transcribed(self, transcript: str) -> None:
        """Called after user's speech is transcribed"""
        self.transition_to(State.WAITING_FOR_USER_INPUT)
        self.conversation_history.append({
            "role": "user",
            "content": transcript,
            "timestamp": datetime.utcnow().isoformat()
        })
    
    def resume_agent_guidance(self) -> None:
        """Resume agent output after interruption"""
        self.transition_to(State.AGENT_SPEAKING)
    
    def mark_step_complete(self, step_num: int) -> None:
        """Mark a repair step as complete"""
        if step_num not in self.steps_completed:
            self.steps_completed.append(step_num)
        self.current_step = step_num + 1
    
    def identify_component(self, name: str, location: str) -> None:
        """Record identified component"""
        self.identified_components[name] = location
    
    def add_agent_message(self, content: str) -> None:
        """Add agent response to history"""
        self.conversation_history.append({
            "role": "assistant",
            "content": content,
            "timestamp": datetime.utcnow().isoformat()
        })
    
    def to_checkpoint_dict(self) -> Dict[str, Any]:
        """Convert to Firestore checkpoint format"""
        return {
            "model": self.model_id,
            "user_id": self.user_id,
            "start_time": self.start_time.isoformat(),
            "last_checkpoint": datetime.utcnow().isoformat(),
            "repair_state": {
                "current_step": self.current_step,
                "steps_completed": self.steps_completed,
                "identified_components": self.identified_components,
            },
            "conversation_history": self.conversation_history,
            "status": "in_progress" if self.state != State.COMPLETED else "completed",
        }
    
    def get_context_for_agent(self) -> str:
        """Generate context summary for agent"""
        completed_str = ", ".join([str(s) for s in self.steps_completed])
        components_str = ", ".join([f"{k} ({v})" for k, v in self.identified_components.items()])
        
        return f"""You were guiding a car repair for {self.model_id}.
Steps completed: {completed_str}
Current step: {self.current_step}
Identified components: {components_str}
Continue with the next step."""
