import { useMemo, useRef, useState } from 'react';
import { Button, StyleSheet, Text, View } from 'react-native';
import { Camera, useCameraDevice, useCameraPermission } from 'react-native-vision-camera';
import { accessToken } from './auth';
import { Modality, NexidApiError, NexidBiometricsClient, type VerificationResult } from './nexid';

const NEXID_URL = 'http://localhost:8080';

/** Front camera → 3 photos → 1:1 face verification. */
export function FaceVerifyScreen({ subjectId }: { subjectId: string }) {
  const client = useMemo(() => new NexidBiometricsClient(NEXID_URL, accessToken), []);
  const device = useCameraDevice('front');
  const { hasPermission, requestPermission } = useCameraPermission();
  const camera = useRef<Camera>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<VerificationResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const verify = async () => {
    if (!camera.current) return;
    setBusy(true);
    setError(null);
    try {
      // Several frames let the face service check liveness and frame consistency.
      const images = [];
      for (let i = 0; i < 3; i++) {
        const photo = await camera.current.takePhoto({ enableShutterSound: false });
        images.push({ uri: photo.path, type: 'image/jpeg' });
      }
      setResult(await client.verify(Modality.Face, subjectId, { images, source: 'Camera' }));
    } catch (e) {
      setError(e instanceof NexidApiError ? (e.captureRejected ? `Please retake: ${e.detail}` : `${e.title} (${e.code})`) : 'Verification failed.');
    } finally {
      setBusy(false);
    }
  };

  if (!hasPermission) return <Button title="Allow camera" onPress={requestPermission} />;
  if (!device) return <Text>No front camera.</Text>;
  return (
    <View style={styles.root}>
      <Camera ref={camera} style={styles.camera} device={device} isActive photo />
      <Button title={busy ? 'Verifying…' : 'Verify face'} onPress={verify} disabled={busy} />
      {result && (
        <Text accessibilityLiveRegion="polite" style={{ color: result.decision === 'Match' ? '#1f7a3a' : '#c1121f', fontSize: 18 }}>
          {result.decision} · score {result.score ?? '—'} / threshold {result.threshold}{result.reason ? ` · ${result.reason}` : ''}
        </Text>
      )}
      {error && <Text style={{ color: '#c1121f' }}>{error}</Text>}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, padding: 16, gap: 12 },
  camera: { aspectRatio: 3 / 4, borderRadius: 16, overflow: 'hidden' },
});
