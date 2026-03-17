"""
Test Suite: Interruption Flow (Priority #1)

Tests the core state machine behavior:
- User interrupts agent mid-sentence
- Agent pauses and processes user input
- Context is preserved
- Agent resumes from correct state
"""

import pytest
from datetime import datetime
from state_machine import RepairSession, State


@pytest.fixture
def repair_session():
    """Create a fresh repair session for testing"""
    session = RepairSession(
        session_id="test_session_001",
        model_id="honda_civic_2018",
        user_id="test_user"
    )
    return session


class TestStateMachine:
    """Test state machine transitions"""
    
    def test_initial_state_is_idle(self, repair_session):
        """Session starts in IDLE state"""
        assert repair_session.state == State.IDLE
    
    def test_valid_transition_idle_to_agent_speaking(self, repair_session):
        """Can transition from IDLE to AGENT_SPEAKING"""
        repair_session.transition_to(State.AGENT_SPEAKING)
        assert repair_session.state == State.AGENT_SPEAKING
    
    def test_invalid_transition_raises_error(self, repair_session):
        """Invalid state transitions raise ValueError"""
        with pytest.raises(ValueError):
            repair_session.transition_to(State.INTERRUPTION_DETECTED)  # Can't interrupt from IDLE
    
    def test_all_valid_transitions(self, repair_session):
        """Test the full valid transition cycle"""
        repair_session.transition_to(State.AGENT_SPEAKING)
        repair_session.transition_to(State.INTERRUPTION_DETECTED)
        repair_session.transition_to(State.WAITING_FOR_USER_INPUT)
        repair_session.transition_to(State.AGENT_SPEAKING)
        repair_session.transition_to(State.COMPLETED)
        
        assert repair_session.state == State.COMPLETED


class TestInterruptionFlow:
    """Test the interruption handling workflow"""
    
    def test_vad_detects_speech_during_agent_speaking(self, repair_session):
        """When agent is speaking, VAD detection triggers interruption"""
        repair_session.transition_to(State.AGENT_SPEAKING)
        repair_session.on_vad_speech_detected()
        
        assert repair_session.state == State.INTERRUPTION_DETECTED
    
    def test_vad_does_not_interrupt_when_idle(self, repair_session):
        """VAD detection does nothing if not agent speaking"""
        repair_session.on_vad_speech_detected()
        
        # Should still be IDLE
        assert repair_session.state == State.IDLE
    
    def test_full_interruption_sequence(self, repair_session):
        """Complete flow: agent speaking -> interruption -> processing -> resume"""
        # Start repair
        repair_session.transition_to(State.AGENT_SPEAKING)
        repair_session.add_agent_message("Remove the serpentine belt...")
        assert repair_session.state == State.AGENT_SPEAKING
        assert len(repair_session.conversation_history) == 1
        
        # User interrupts
        repair_session.on_vad_speech_detected()
        assert repair_session.state == State.INTERRUPTION_DETECTED
        
        # User asks question
        repair_session.on_user_transcribed("What is the serpentine belt?")
        assert repair_session.state == State.WAITING_FOR_USER_INPUT
        assert len(repair_session.conversation_history) == 2
        assert repair_session.conversation_history[-1]["role"] == "user"
        
        # Agent answers
        repair_session.add_agent_message("The serpentine belt is the rubber loop that drives...")
        
        # Resume guidance
        repair_session.resume_agent_guidance()
        assert repair_session.state == State.AGENT_SPEAKING
    
    def test_context_preserved_across_interruption(self, repair_session):
        """Step progress and identified components are preserved"""
        repair_session.transition_to(State.AGENT_SPEAKING)
        
        # Mark progress
        repair_session.mark_step_complete(1)
        repair_session.identify_component("battery", "top left corner")
        
        # Interrupt
        repair_session.on_vad_speech_detected()
        repair_session.on_user_transcribed("Where is the alternator?")
        
        # Check context preserved
        assert repair_session.current_step == 2
        assert repair_session.steps_completed == [1]
        assert repair_session.identified_components["battery"] == "top left corner"
    
    def test_multiple_interruptions(self, repair_session):
        """Multiple interruptions in one session"""
        repair_session.transition_to(State.AGENT_SPEAKING)
        repair_session.add_agent_message("Step 1: Disconnect battery")
        repair_session.mark_step_complete(1)
        
        # First interruption
        repair_session.on_vad_speech_detected()
        repair_session.on_user_transcribed("Is this safe?")
        repair_session.add_agent_message("Yes, always disconnect first")
        repair_session.resume_agent_guidance()
        
        # Second interruption
        repair_session.add_agent_message("Step 2: Remove serpentine belt")
        repair_session.mark_step_complete(2)
        repair_session.on_vad_speech_detected()
        repair_session.on_user_transcribed("I see a tensioner")
        repair_session.add_agent_message("Good catch! That's the tensioner.")
        repair_session.resume_agent_guidance()
        
        # Verify full history
        assert len(repair_session.conversation_history) == 6  # 3 agent + 3 user
        assert repair_session.steps_completed == [1, 2]
    
    def test_conversation_history_timestamps(self, repair_session):
        """All messages have timestamps"""
        repair_session.transition_to(State.AGENT_SPEAKING)
        repair_session.add_agent_message("Test message")
        repair_session.on_user_transcribed("User response")
        
        for msg in repair_session.conversation_history:
            assert "timestamp" in msg
            assert msg["timestamp"]  # Non-empty ISO format


class TestComponentTracking:
    """Test component identification tracking"""
    
    def test_identify_component(self, repair_session):
        """Record identified components"""
        repair_session.identify_component("alternator", "right side")
        repair_session.identify_component("battery", "top left")
        
        assert repair_session.identified_components["alternator"] == "right side"
        assert repair_session.identified_components["battery"] == "top left"
    
    def test_component_context_in_agent_summary(self, repair_session):
        """Agent context includes identified components"""
        repair_session.identify_component("pump", "bottom right")
        repair_session.mark_step_complete(1)
        
        context = repair_session.get_context_for_agent()
        
        assert "pump" in context
        assert "bottom right" in context
        assert "Current step: 2" in context


class TestStepTracking:
    """Test repair step completion tracking"""
    
    def test_mark_step_complete(self, repair_session):
        """Track completed steps"""
        repair_session.mark_step_complete(1)
        repair_session.mark_step_complete(2)
        
        assert repair_session.steps_completed == [1, 2]
        assert repair_session.current_step == 3
    
    def test_no_duplicate_steps(self, repair_session):
        """Completing same step twice doesn't duplicate"""
        repair_session.mark_step_complete(1)
        repair_session.mark_step_complete(1)
        
        assert repair_session.steps_completed == [1]
    
    def test_checkpoint_dict_includes_progress(self, repair_session):
        """Checkpoint format includes step progress"""
        repair_session.mark_step_complete(1)
        repair_session.identify_component("battery", "top")
        
        checkpoint = repair_session.to_checkpoint_dict()
        
        assert checkpoint["repair_state"]["current_step"] == 2
        assert checkpoint["repair_state"]["steps_completed"] == [1]
        assert "battery" in checkpoint["repair_state"]["identified_components"]


class TestCheckpointing:
    """Test session persistence to Firestore"""
    
    def test_checkpoint_dict_structure(self, repair_session):
        """Checkpoint has correct structure for Firestore"""
        repair_session.transition_to(State.AGENT_SPEAKING)
        repair_session.add_agent_message("Test")
        
        checkpoint = repair_session.to_checkpoint_dict()
        
        assert "model" in checkpoint
        assert "user_id" in checkpoint
        assert "start_time" in checkpoint
        assert "last_checkpoint" in checkpoint
        assert "repair_state" in checkpoint
        assert "conversation_history" in checkpoint
        assert "status" in checkpoint
    
    def test_checkpoint_status_in_progress(self, repair_session):
        """Status is 'in_progress' for active session"""
        repair_session.transition_to(State.AGENT_SPEAKING)
        checkpoint = repair_session.to_checkpoint_dict()
        
        assert checkpoint["status"] == "in_progress"
    
    def test_checkpoint_status_completed(self, repair_session):
        """Status is 'completed' when session ends"""
        repair_session.transition_to(State.AGENT_SPEAKING)
        repair_session.transition_to(State.COMPLETED)
        checkpoint = repair_session.to_checkpoint_dict()
        
        assert checkpoint["status"] == "completed"


# Run tests with: pytest test_interruption_flow.py -v
