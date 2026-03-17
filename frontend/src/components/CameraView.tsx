import React, { useEffect, useRef, useState } from 'react';

interface CameraViewProps {
  sessionId: string;
  onVADDetected: () => void;
  onTranscript: (transcript: string) => void;
}

const CameraView: React.FC<CameraViewProps> = ({
  sessionId,
  onVADDetected,
  onTranscript
}) => {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const startCamera = async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { width: 1280, height: 720 },
          audio: true
        });

        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          setIsStreaming(true);
        }

        // Initialize Web Speech API for VAD
        const SpeechRecognition = (window as any).SpeechRecognition ||
                                   (window as any).webkitSpeechRecognition;
        const recognition = new SpeechRecognition();

        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.onstart = () => console.log('Speech recognition started');
        recognition.onresult = (event: any) => {
          let interim = '';
          for (let i = event.resultIndex; i < event.results.length; i++) {
            const transcript = event.results[i][0].transcript;
            if (event.results[i].isFinal) {
              onTranscript(transcript);
            } else {
              interim += transcript;
            }
          }
        };
        recognition.onerror = (event: any) => {
          console.error('Speech recognition error:', event.error);
        };

        recognition.start();

        // Trigger VAD detection on audio input
        const audioContext = new (window as any).AudioContext();
        const mediaStream = audioContext.createMediaStreamSource(stream);
        const analyser = audioContext.createAnalyser();
        mediaStream.connect(analyser);

        const dataArray = new Uint8Array(analyser.frequencyBinCount);
        let isSpeaking = false;

        const checkAudio = () => {
          analyser.getByteFrequencyData(dataArray);
          const average = dataArray.reduce((a, b) => a + b) / dataArray.length;

          if (average > 30 && !isSpeaking) {
            isSpeaking = true;
            onVADDetected();
          } else if (average < 30) {
            isSpeaking = false;
          }

          requestAnimationFrame(checkAudio);
        };

        checkAudio();
      } catch (err) {
        setError(String(err));
        console.error('Camera error:', err);
      }
    };

    startCamera();

    return () => {
      if (videoRef.current?.srcObject) {
        (videoRef.current.srcObject as MediaStream)
          .getTracks()
          .forEach(track => track.stop());
      }
    };
  }, [onVADDetected, onTranscript]);

  return (
    <div className="camera-container">
      {error && <div className="error-message">{error}</div>}
      <video
        ref={videoRef}
        autoPlay
        playsInline
        className="video-stream"
      />
      <div className="camera-status">
        {isStreaming ? '📹 Camera Active' : '⏳ Starting camera...'}
      </div>
    </div>
  );
};

export default CameraView;
