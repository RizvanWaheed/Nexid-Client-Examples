import { useCallback, useEffect, useRef, useState } from 'react';

/** getUserMedia camera bound to a <video>, with JPEG frame capture. */
export function useCamera(facingMode: 'user' | 'environment' = 'user') {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const start = useCallback(async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode, width: { ideal: 1280 }, height: { ideal: 720 } } });
      streamRef.current = stream;
      if (videoRef.current) videoRef.current.srcObject = stream;
      setReady(true);
    } catch {
      setError('Camera permission is required.');
    }
  }, [facingMode]);

  useEffect(() => () => streamRef.current?.getTracks().forEach(t => t.stop()), []);

  const capture = useCallback(async (count = 1, intervalMs = 120): Promise<Blob[]> => {
    const video = videoRef.current;
    if (!video?.videoWidth) throw new Error('Camera is not ready.');
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext('2d')!;
    const frames: Blob[] = [];
    for (let i = 0; i < count; i++) {
      ctx.drawImage(video, 0, 0);
      frames.push(await new Promise<Blob>((ok, fail) => canvas.toBlob(b => (b ? ok(b) : fail(new Error('Encoding failed'))), 'image/jpeg', 0.92)));
      if (i < count - 1) await new Promise(r => setTimeout(r, intervalMs));
    }
    return frames;
  }, []);

  return { videoRef, ready, error, start, capture };
}
