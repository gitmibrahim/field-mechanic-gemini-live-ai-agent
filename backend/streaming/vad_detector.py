"""
Voice Activity Detection (VAD)
Detects when user starts speaking to interrupt agent
"""

import logging
from google.cloud import speech_v1

logger = logging.getLogger(__name__)

class VADDetector:
    """Detects speech in audio stream"""
    
    def __init__(self):
        self.speech_client = speech_v1.SpeechClient()
        self.is_speaking = False
    
    def detect_speech(self, audio_content: bytes) -> bool:
        """
        Detect if audio contains speech
        
        Args:
            audio_content: Raw audio bytes (16kHz, mono, PCM)
        
        Returns:
            True if speech detected, False otherwise
        """
        try:
            # Use streaming recognition with interim results
            config = speech_v1.RecognitionConfig(
                encoding=speech_v1.RecognitionConfig.AudioEncoding.LINEAR16,
                sample_rate_hertz=16000,
                language_code="en-US",
                enable_automatic_punctuation=True,
            )
            
            audio = speech_v1.RecognitionAudio(content=audio_content)
            
            response = self.speech_client.recognize(config=config, audio=audio)
            
            # Check if any results were returned
            has_speech = len(response.results) > 0
            
            if has_speech:
                logger.debug("Speech detected in audio")
            
            return has_speech
        
        except Exception as e:
            logger.error(f"Error in VAD: {e}")
            return False
    
    def get_transcript(self, audio_content: bytes) -> str:
        """
        Get transcript from audio
        
        Args:
            audio_content: Raw audio bytes
        
        Returns:
            Transcribed text
        """
        try:
            config = speech_v1.RecognitionConfig(
                encoding=speech_v1.RecognitionConfig.AudioEncoding.LINEAR16,
                sample_rate_hertz=16000,
                language_code="en-US",
                enable_automatic_punctuation=True,
            )
            
            audio = speech_v1.RecognitionAudio(content=audio_content)
            response = self.speech_client.recognize(config=config, audio=audio)
            
            transcripts = []
            for result in response.results:
                for alternative in result.alternatives:
                    transcripts.append(alternative.transcript)
            
            transcript = " ".join(transcripts)
            logger.info(f"Transcribed: {transcript}")
            return transcript
        
        except Exception as e:
            logger.error(f"Error transcribing audio: {e}")
            return ""

