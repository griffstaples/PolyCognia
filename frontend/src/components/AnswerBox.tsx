import { useState } from 'react';
import MicButton from './MicButton';

// A text box you can type into or speak into. Recording appends the transcribed
// text to the box, so you can review or edit it before submitting.

interface Props {
  value: string;
  onChange: (text: string) => void;
  hint: string; // topic name, helps the transcriber with technical words
  disabled?: boolean;
}

export default function AnswerBox({ value, onChange, hint, disabled }: Props) {
  const [micBusy, setMicBusy] = useState(false);

  return (
    <div
      className={`rounded-2xl border bg-stone-900/80 transition-colors focus-within:border-amber-400/50 ${
        micBusy ? 'border-rose-400/50' : 'border-white/10'
      }`}
    >
      <textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Speak or type your answer..."
        rows={6}
        disabled={disabled || micBusy}
        className="block w-full resize-y bg-transparent px-5 pt-4 pb-2 text-stone-100 placeholder-stone-500 focus:outline-none disabled:opacity-60"
      />
      <div className="border-t border-white/[0.06] px-3 py-2.5">
        <MicButton
          hint={hint}
          disabled={disabled}
          onBusyChange={setMicBusy}
          onText={(text) => onChange(value ? `${value} ${text}` : text)}
        />
      </div>
    </div>
  );
}
