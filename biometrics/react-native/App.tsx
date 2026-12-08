import { useState } from 'react';
import { Button, SafeAreaView } from 'react-native';
import { signIn } from './src/auth';
import { FaceVerifyScreen } from './src/FaceVerifyScreen';

export default function App() {
  const [signedIn, setSignedIn] = useState(false);
  return (
    <SafeAreaView style={{ flex: 1 }}>
      {signedIn
        // The subject to verify, e.g. from a search screen or a scanned CNIC lookup.
        ? <FaceVerifyScreen subjectId="00000000-0000-0000-0000-000000000000" />
        : <Button title="Sign in" onPress={() => signIn().then(() => setSignedIn(true))} />}
    </SafeAreaView>
  );
}
