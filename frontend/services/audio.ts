const TARGET_SAMPLE_RATE = 16000;

export function isRecordingSupported(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.MediaRecorder !== "undefined" &&
    typeof navigator.mediaDevices?.getUserMedia === "function"
  );
}

function pickMimeType(): string | undefined {
  if (typeof MediaRecorder === "undefined") return undefined;
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/ogg;codecs=opus",
    "audio/mp4",
  ];
  return candidates.find((type) => MediaRecorder.isTypeSupported(type));
}

export interface WavRecording {
  blob: Blob;
  durationSeconds: number;
}

function encodeWav(channel: Float32Array, sampleRate: number): Blob {
  const buffer = new ArrayBuffer(44 + channel.length * 2);
  const view = new DataView(buffer);
  const writeText = (offset: number, text: string) => {
    for (let index = 0; index < text.length; index += 1) {
      view.setUint8(offset + index, text.charCodeAt(index));
    }
  };

  writeText(0, "RIFF");
  view.setUint32(4, 36 + channel.length * 2, true);
  writeText(8, "WAVE");
  writeText(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeText(36, "data");
  view.setUint32(40, channel.length * 2, true);

  let offset = 44;
  for (const sample of channel) {
    const clamped = Math.max(-1, Math.min(1, sample));
    view.setInt16(offset, clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff, true);
    offset += 2;
  }
  return new Blob([buffer], { type: "audio/wav" });
}

async function decodeAndEncode(blob: Blob): Promise<WavRecording> {
  const AudioContextClass =
    window.AudioContext ??
    (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AudioContextClass) {
    throw new Error("This browser cannot decode recorded audio.");
  }
  const context = new AudioContextClass();
  try {
    const decoded = await context.decodeAudioData(await blob.arrayBuffer());
    const durationSeconds = decoded.duration;
    const frameCount = Math.max(1, Math.ceil(durationSeconds * TARGET_SAMPLE_RATE));
    const offline = new OfflineAudioContext(1, frameCount, TARGET_SAMPLE_RATE);
    const source = offline.createBufferSource();
    source.buffer = decoded;
    source.connect(offline.destination);
    source.start();
    const resampled = await offline.startRendering();
    return { blob: encodeWav(resampled.getChannelData(0), TARGET_SAMPLE_RATE), durationSeconds };
  } finally {
    await context.close();
  }
}

export async function startWavRecording(
  onData: (recording: WavRecording) => void | Promise<void>,
  onError: (message: string) => void,
  maxDurationSeconds = 30,
): Promise<() => void> {
  if (!isRecordingSupported()) {
    throw new Error("Microphone recording is not supported in this browser.");
  }
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 },
  });
  const mimeType = pickMimeType();
  const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
  const chunks: BlobPart[] = [];
  let finished = false;
  let timer: number | undefined;

  const cleanup = () => {
    if (timer !== undefined) window.clearTimeout(timer);
    for (const track of stream.getTracks()) track.stop();
  };

  const finish = async () => {
    if (finished) return;
    finished = true;
    cleanup();
    try {
      const container = new Blob(chunks, { type: recorder.mimeType || mimeType });
      const recording = await decodeAndEncode(container);
      await onData(recording);
    } catch {
      onError("The recording could not be converted to audio. Please try again.");
    }
  };

  recorder.ondataavailable = (event) => {
    if (event.data.size > 0) chunks.push(event.data);
  };
  recorder.onstop = () => {
    void finish();
  };
  recorder.onerror = () => {
    finished = true;
    cleanup();
    onError("Microphone recording failed.");
  };

  recorder.start();
  timer = window.setTimeout(() => {
    if (recorder.state === "recording") recorder.stop();
  }, maxDurationSeconds * 1000);

  return () => {
    if (timer !== undefined) window.clearTimeout(timer);
    if (recorder.state === "recording") recorder.stop();
    else cleanup();
  };
}
