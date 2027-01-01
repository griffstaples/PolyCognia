import { useRef, useState } from 'react';
import { transcribe } from '../api';

// Record from the microphone, then send the audio for transcription and hand the
// text to onText. Used by AnswerBox (exams) and ChatWindow (free play).

interface Props {
  onText: (text: string) => void;
  hint: string; // e.g. the topic name, helps the transcriber with technical words
  disabled?: boolean;
  onBusyChange?: (busy: boolean) => void; // true while recording or transcribing
  label?: string;
}

export default function MicButton({ onText, hint, disabled, onBusyChange, label = 'Record answer' }: Props) {
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [error, setError] = useState('');
  const recorder = useRef<MediaRecorder | null>(null);

  const start = async () => {
    setError('');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks: Blob[] = [];
      const rec = new MediaRecorder(stream);
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop()); // release the microphone
        setTranscribing(true);
        try {
          const { text } = await transcribe(new Blob(chunks, { type: rec.mimeType }), hint);
          onText(text);
        } catch (err) {
          setError(err instanceof Error ? err.message : 'Transcription failed');
        } finally {
          setTranscribing(false);
          onBusyChange?.(false);
        }
      };
      rec.start();
      recorder.current = rec;
      setRecording(true);
      onBusyChange?.(true);
    } catch {
      setError('Could not access the microphone.');
    }
  };

  const stop = () => {
    recorder.current?.stop();
    setRecording(false);
  };

  return (
    <div className="flex items-center gap-3">
      <button
        type="button"
        onClick={recording ? stop : start}
        disabled={disabled || transcribing}
        className={`btn ${recording ? 'bg-rose-500 text-white hover:bg-rose-400' : 'btn-secondary'}`}
      >
        {/* A dot that pulses while the microphone is live. */}
        <span className="relative flex size-2.5">
          {recording && <span className="absolute inline-flex size-full animate-ping rounded-full bg-white/80" />}
          <span className={`relative inline-flex size-2.5 rounded-full ${recording ? 'bg-white' : 'bg-rose-400'}`} />
        </span>
        {recording ? 'Stop recording' : label}
      </button>
      {recording && <span className="text-sm text-rose-300">Listening</span>}
      {transcribing && <span className="loading text-sm text-stone-400">Transcribing</span>}
      {error && <span className="text-sm text-rose-300">{error}</span>}
    </div>
  );
}
