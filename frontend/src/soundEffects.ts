let audioContext: AudioContext | null = null;
const rotorSounds = new Map<
  string,
  { carrier: OscillatorNode; modulation: OscillatorNode; gain: GainNode }
>();

function getAudioContext() {
  if (typeof window === "undefined" || !window.AudioContext) return null;
  audioContext ??= new window.AudioContext();
  return audioContext;
}

function resumeAudioContext(context: AudioContext) {
  if (context.state === "suspended") {
    void context.resume().catch(() => undefined);
  }
}

export function unlockSoundEffects() {
  const context = getAudioContext();
  if (context) resumeAudioContext(context);
}

function playTone(frequency: number, duration: number, delay = 0) {
  const context = getAudioContext();
  if (!context) return;
  if (context.state !== "running") {
    void context.resume().then(
      () => playTone(frequency, duration, delay),
      () => undefined,
    );
    return;
  }

  const start = context.currentTime + delay;
  const oscillator = context.createOscillator();
  const gain = context.createGain();
  oscillator.type = "sine";
  oscillator.frequency.setValueAtTime(frequency, start);
  oscillator.frequency.exponentialRampToValueAtTime(frequency * 1.25, start + duration);
  gain.gain.setValueAtTime(0.0001, start);
  gain.gain.exponentialRampToValueAtTime(0.045, start + 0.025);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);
  oscillator.connect(gain);
  gain.connect(context.destination);
  oscillator.start(start);
  oscillator.stop(start + duration + 0.01);
}

export function playTakeoffSound() {
  playTone(330, 0.18);
  playTone(440, 0.22, 0.16);
  playTone(554, 0.3, 0.34);
}

export function playLandingSound() {
  playTone(523, 0.2);
  playTone(392, 0.3, 0.2);
}

export function startRotorSound(droneId: string) {
  const context = getAudioContext();
  if (!context || rotorSounds.has(droneId)) return;
  if (context.state !== "running") {
    void context.resume().then(
      () => startRotorSound(droneId),
      () => undefined,
    );
    return;
  }

  const carrier = context.createOscillator();
  const modulation = context.createOscillator();
  const modulationGain = context.createGain();
  const gain = context.createGain();
  carrier.type = "sawtooth";
  carrier.frequency.value = 72;
  modulation.frequency.value = 24;
  modulationGain.gain.value = 0.004;
  gain.gain.value = 0.008;
  modulation.connect(modulationGain);
  modulationGain.connect(gain.gain);
  carrier.connect(gain);
  gain.connect(context.destination);
  carrier.start();
  modulation.start();
  rotorSounds.set(droneId, { carrier, modulation, gain });
}

export function stopRotorSound(droneId: string) {
  const sound = rotorSounds.get(droneId);
  const context = audioContext;
  if (!context || !sound) return;

  sound.gain.gain.cancelScheduledValues(context.currentTime);
  sound.gain.gain.setTargetAtTime(0, context.currentTime, 0.04);
  sound.carrier.stop(context.currentTime + 0.2);
  sound.modulation.stop(context.currentTime + 0.2);
  rotorSounds.delete(droneId);
}

export function stopAllRotorSounds() {
  for (const droneId of rotorSounds.keys()) stopRotorSound(droneId);
}
