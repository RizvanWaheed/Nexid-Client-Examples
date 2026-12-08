import { useCallback } from 'react';
import { Modality, NexidApiError } from '@nexid/biometrics';
import { useNexid } from './NexidProvider';
import { useAsyncAction } from './useAsyncAction';
import { useCamera } from './useCamera';

/** Live camera → 3 frames → 1:1 face verification. */
export function FaceVerify({ subjectId }: { subjectId: string }) {
  const client = useNexid();
  const camera = useCamera('user');
  const verifyFace = useCallback(async () => {
    // Several frames let the face service check liveness and frame consistency.
    const images = await camera.capture(3);
    return client.modality(Modality.Face).verify(subjectId, { images, source: 'Camera' });
  }, [client, camera, subjectId]);
  const [state, verify] = useAsyncAction(verifyFace);

  const message = state.error instanceof NexidApiError
    ? (state.error.captureRejected ? `Please retake: ${state.error.detail}` : `${state.error.title} (${state.error.code})`)
    : state.error?.message;

  return (
    <section>
      <video ref={camera.videoRef} autoPlay playsInline muted style={{ width: '100%', maxWidth: 480, borderRadius: 12, background: '#111' }} />
      {!camera.ready
        ? <button type="button" onClick={camera.start}>Start camera</button>
        : <button type="button" onClick={() => verify()} disabled={state.busy}>{state.busy ? 'Verifying…' : 'Verify'}</button>}
      {state.data && (
        <p role="status" style={{ color: state.data.decision === 'Match' ? '#1f7a3a' : '#c1121f' }}>
          {state.data.decision} · score {state.data.score ?? '—'} / threshold {state.data.threshold}
          {state.data.reason && ` · ${state.data.reason}`}
        </p>
      )}
      {(message || camera.error) && <p role="alert">{message ?? camera.error}</p>}
    </section>
  );
}
