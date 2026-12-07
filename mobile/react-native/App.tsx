/**
 * Nexid example · React Native (Expo) app for Android and iOS. Sign in with the system browser, call the Orders API,
 * ask it which actions an order allows (GET /orders/{id}/actions: the API asks Nexid Authorization), and act on the
 * answer.
 */
import { useEffect, useState } from 'react';
import { Button, SafeAreaView, ScrollView, StyleSheet, Text, View } from 'react-native';
import * as Nexid from './src/nexid';

const ORDERS = ['o-1001', 'o-1002', 'o-1003'];

interface Action {
  name: string;
  allowed: boolean;
  obligations: string[];
}

export default function App() {
  const [tokens, setTokens] = useState<Nexid.Tokens>();
  const [ended, setEnded] = useState<string>();
  const [output, setOutput] = useState('');
  const [allowed, setAllowed] = useState<Record<string, string[]>>({});
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    Nexid.onTokensChanged((t, reason) => {
      setTokens(t);
      if (reason) setEnded(reason);
    });
    Nexid.loadTokens().then(setTokens);
    const timer = setInterval(() => setNow(Date.now()), 1000); // access-token countdown
    return () => clearInterval(timer);
  }, []);

  const perform = (work: () => Promise<string | undefined>) =>
    work()
      .then(text => text !== undefined && setOutput(text))
      .catch(error => setOutput(error instanceof Nexid.SessionEndedError ? '' : String(error?.message ?? error)));

  const call = (method: 'GET' | 'POST', path: string) =>
    perform(async () => {
      const { status, body } = await Nexid.callApi(method, path);
      return `${method} ${path} → ${status}\n${body}`;
    });

  /** The buttons follow Nexid's decisions. Only a hint for the UI: the API decides again when the action is called. */
  const checkActions = (order: string) =>
    perform(async () => {
      const { status, body } = await Nexid.callApi('GET', `/orders/${order}/actions`);
      if (status !== 200) return `GET /orders/${order}/actions → ${status}\n${body}`;
      const actions = (JSON.parse(body) as { actions: Action[] }).actions;
      setAllowed(a => ({ ...a, [order]: actions.filter(x => x.allowed).map(x => x.name) }));
      return `${order}: ` + actions.map(x => `${x.allowed ? '✔' : '✘'} ${x.name}${x.obligations.length ? ` (${x.obligations.join(',')})` : ''}`).join('  ');
    });

  if (!tokens) {
    return (
      <SafeAreaView style={styles.page}>
        <Text style={styles.title}>Nexid example · React Native</Text>
        {ended && <Text style={styles.note}>Your sign-in session has ended. {ended}</Text>}
        <Text>Authorization code + PKCE in the system browser, public client, tokens in secure storage.</Text>
        <Button
          title="Sign in with Nexid"
          onPress={() =>
            perform(async () => {
              setEnded(undefined);
              await Nexid.signIn();
              return '';
            })
          }
        />
        <Text style={styles.mono}>{output}</Text>
      </SafeAreaView>
    );
  }

  const user = Nexid.jwtPayload(tokens.idToken);
  const left = Math.max(0, Math.floor((tokens.expiresAt - now) / 1000));
  return (
    <SafeAreaView style={styles.page}>
      <ScrollView>
        <Text style={styles.title}>Signed in as {String(user.name ?? user.email ?? user.sub ?? '')}</Text>
        <Text>
          Access token expires in {Math.floor(left / 60)}:{String(left % 60).padStart(2, '0')} (renewed within 60 s of expiry, before an API call)
        </Text>
        <Button title="GET /me" onPress={() => call('GET', '/me')} />
        <Button title="GET /orders" onPress={() => call('GET', '/orders')} />
        {ORDERS.map(order => (
          <View key={order} style={styles.row}>
            <Button title={`${order}: what may I do?`} onPress={() => checkActions(order)} />
            <Button title="Approve" disabled={!allowed[order]?.includes('approve')} onPress={() => call('POST', `/orders/${order}/approve`)} />
            <Button title="Export" disabled={!allowed[order]?.includes('export')} onPress={() => call('GET', `/orders/${order}/export`)} />
          </View>
        ))}
        <Button
          title="Renew now"
          onPress={() =>
            perform(async () => {
              await Nexid.freshToken(true);
              return 'Renewed: new access token and new refresh token.';
            })
          }
        />
        <Button
          title="Expire access token now"
          onPress={() =>
            perform(async () => {
              await Nexid.expireNow();
              return 'Access token marked as expired. The next API call renews it first.';
            })
          }
        />
        <Button
          title="Sign out"
          color="#b42318"
          onPress={() =>
            perform(async () => {
              await Nexid.signOut();
              setAllowed({});
              return '';
            })
          }
        />
        <Text style={styles.mono} selectable>
          {output}
        </Text>
        <Text style={styles.mono} selectable>
          ID token claims: {JSON.stringify(user, null, 2)}
        </Text>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, padding: 16, gap: 8 },
  title: { fontSize: 20, fontWeight: '600', marginVertical: 8 },
  note: { backgroundColor: '#fff8e1', padding: 8 },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 4 },
  mono: { fontFamily: 'monospace', fontSize: 12, marginTop: 8 },
});
