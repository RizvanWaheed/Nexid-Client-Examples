/** Grabs JPEG frames from a <video> showing a getUserMedia stream. */
export async function captureFrames(video: HTMLVideoElement, count = 1, intervalMs = 120, quality = 0.92): Promise<Blob[]> {
  const canvas = document.createElement('canvas');
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  const ctx = canvas.getContext('2d');
  if (!ctx || !canvas.width) throw new Error('Camera is not ready.');
  const frames: Blob[] = [];
  for (let i = 0; i < count; i++) {
    ctx.drawImage(video, 0, 0);
    frames.push(await new Promise<Blob>((resolve, reject) =>
      canvas.toBlob(b => (b ? resolve(b) : reject(new Error('Frame encoding failed.'))), 'image/jpeg', quality)));
    if (i < count - 1) await new Promise(r => setTimeout(r, intervalMs));
  }
  return frames;
}
