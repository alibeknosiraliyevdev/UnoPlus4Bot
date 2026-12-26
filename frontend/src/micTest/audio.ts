// What voice chat needs from the phone, one piece at a time.

const PERMISSION_SECONDS = 30;
const CONNECTION_SECONDS = 10;

const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

/** Ask for the microphone. Some built-in browsers never answer, so do not wait forever. */
export async function openMicrophone(): Promise<MediaStream> {
  if (!navigator.mediaDevices?.getUserMedia) throw new DOMException("", "NotSupportedError");
  let isLate = false;
  const request = navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
  });
  void request.then((stream) => isLate && close(stream)).catch(() => undefined);
  const timeout = wait(PERMISSION_SECONDS * 1000).then(() => {
    isLate = true;
    throw new DOMException("", "TimeoutError");
  });
  return Promise.race([request, timeout]);
}

export function close(stream: MediaStream): void {
  stream.getTracks().forEach((track) => track.stop());
}

/** Report how loud the microphone is, from 0 to 1, until the returned function is called. */
export function watchLevel(
  context: AudioContext,
  stream: MediaStream,
  onLevel: (level: number) => void,
): () => void {
  const source = context.createMediaStreamSource(stream);
  const analyser = context.createAnalyser();
  const samples = new Float32Array(analyser.fftSize);
  source.connect(analyser);
  const timer = setInterval(() => {
    analyser.getFloatTimeDomainData(samples);
    const power = samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length;
    onLevel(Math.min(1, Math.sqrt(power) * 5));
  }, 60);
  return () => {
    clearInterval(timer);
    source.disconnect();
  };
}

/** Send the voice over a real call between two ends on this phone, and see that it arrives. */
export async function callMyself(stream: MediaStream): Promise<boolean> {
  if (!("RTCPeerConnection" in window)) return false;
  const [caller, listener] = [new RTCPeerConnection(), new RTCPeerConnection()];
  try {
    caller.onicecandidate = ({ candidate }) => void listener.addIceCandidate(candidate ?? undefined);
    listener.onicecandidate = ({ candidate }) => void caller.addIceCandidate(candidate ?? undefined);
    stream.getAudioTracks().forEach((track) => caller.addTrack(track, stream));
    await caller.setLocalDescription(await caller.createOffer());
    await listener.setRemoteDescription(caller.localDescription!);
    await listener.setLocalDescription(await listener.createAnswer());
    await caller.setRemoteDescription(listener.localDescription!);
    for (let second = 0; second < CONNECTION_SECONDS; second += 0.5) {
      await wait(500);
      let packets = 0;
      (await listener.getStats()).forEach((report) => {
        if (report.type === "inbound-rtp") packets += report.packetsReceived ?? 0;
      });
      if (packets > 10) return true;
    }
    return false;
  } finally {
    caller.close();
    listener.close();
  }
}

/** Record the microphone. Returns the address of the recording. */
export async function record(stream: MediaStream, seconds: number): Promise<string> {
  const recorder = new MediaRecorder(stream);
  const parts: Blob[] = [];
  recorder.ondataavailable = ({ data }) => parts.push(data);
  const stopped = new Promise<void>((resolve, reject) => {
    recorder.onstop = () => resolve();
    recorder.onerror = () => reject(new DOMException("", "UnknownError"));
  });
  recorder.start();
  await Promise.race([wait(seconds * 1000), stopped]);
  if (recorder.state !== "inactive") recorder.stop();
  await stopped;
  return URL.createObjectURL(new Blob(parts, { type: recorder.mimeType }));
}
