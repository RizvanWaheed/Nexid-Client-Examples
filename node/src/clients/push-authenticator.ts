import {
  generateKeyPairSync,
  createPrivateKey,
  sign,
  type KeyObject,
} from "node:crypto";
import { existsSync, readFileSync, writeFileSync, chmodSync } from "node:fs";
import { createInterface } from "node:readline/promises";

// Reference phone authenticator for Nexid push approval (otp module), with no dependencies. It does what a phone app
// does, so push MFA can be tried end to end and the device protocol has a working reference:
//
//   npm run push -- activate "nexid-push://activate?origin=…&tenant=…&code=…"   (the link under the QR code)
//   npm run push -- watch                                                         (approve or deny sign-ins and CIBA requests)
//
// The device key is a P-256 key made here; only its public half is sent. Every later request is signed with it over a
// newline-separated message and a millisecond timestamp that must increase (no replay). State: ./push-device.json.

const STATE_FILE = process.env.NEXID_PUSH_STATE ?? "push-device.json";

interface DeviceState {
  origin: string;
  tenant: string;
  deviceId: string;
  userName: string;
  privateKeyPem: string;
  lastTimestamp: number;
}

interface Challenge {
  id: string;
  choices: number[] | null;
  ipAddress: string | null;
  userAgent: string | null;
  organisation: string;
  createdAt: string;
  expiresAt: string;
  /** `signin` (second factor) or `ciba` (an application asks for approval, OpenID Connect CIBA). */
  kind?: "signin" | "ciba";
  client?: string | null;
  bindingMessage?: string | null;
  scopes?: string[] | null;
}

function headers(
  tenant: string,
  extra: Record<string, string> = {},
): Record<string, string> {
  return {
    "Content-Type": "application/json",
    "X-Tenant": tenant,
    "X-Nexid-Csrf": "1",
    ...extra,
  };
}

async function call<T>(url: string, init: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const text = await response.text();
  if (!response.ok)
    throw new Error(
      `${init.method ?? "GET"} ${url} → ${response.status} ${text}`,
    );
  return (text ? JSON.parse(text) : undefined) as T;
}

/** Signs a message with the device key: ECDSA P-256 / SHA-256, raw r‖s (IEEE P1363), base64. */
function signMessage(key: KeyObject, message: string): string {
  return sign("sha256", Buffer.from(message, "utf8"), {
    key,
    dsaEncoding: "ieee-p1363",
  }).toString("base64");
}

/** A strictly increasing millisecond timestamp (the server refuses one that is not newer than the last). */
function nextTimestamp(state: DeviceState): number {
  state.lastTimestamp = Math.max(Date.now(), state.lastTimestamp + 1);
  save(state);
  return state.lastTimestamp;
}

function save(state: DeviceState): void {
  writeFileSync(STATE_FILE, JSON.stringify(state, null, 2));
  try {
    chmodSync(STATE_FILE, 0o600);
  } catch {
    // not supported on this file system
  }
}

function load(): DeviceState {
  if (!existsSync(STATE_FILE))
    throw new Error(
      `No device yet: run "npm run push -- activate <link>" first.`,
    );
  return JSON.parse(readFileSync(STATE_FILE, "utf8")) as DeviceState;
}

async function activate(link: string): Promise<void> {
  const url = new URL(link);
  const origin = url.searchParams.get("origin");
  const tenant = url.searchParams.get("tenant");
  const code = url.searchParams.get("code");
  if (url.protocol !== "nexid-push:" || !origin || !tenant || !code)
    throw new Error("Not a nexid-push://activate link.");

  const { publicKey, privateKey } = generateKeyPairSync("ec", {
    namedCurve: "P-256",
  });
  const spki = publicKey
    .export({ type: "spki", format: "der" })
    .toString("base64");
  const result = await call<{
    deviceId: string;
    tenant: string;
    userName: string;
  }>(`${origin}/api/auth/otp/push/devices/activate`, {
    method: "POST",
    headers: headers(tenant),
    body: JSON.stringify({
      code,
      publicKey: spki,
      name: `Reference authenticator (${process.platform})`,
      platform: "reference",
      pushToken: null,
    }),
  });
  save({
    origin,
    tenant,
    deviceId: result.deviceId,
    userName: result.userName,
    privateKeyPem: privateKey
      .export({ type: "pkcs8", format: "pem" })
      .toString(),
    lastTimestamp: 0,
  });
  console.log(
    `Registered for ${result.userName} in ${result.tenant}. Run "npm run push -- watch" to approve sign-ins.`,
  );
}

async function watch(): Promise<void> {
  const state = load();
  const key = createPrivateKey(state.privateKeyPem);
  const rl = createInterface({ input: process.stdin, output: process.stdout });
  const answered = new Set<string>();
  console.log(
    `Waiting for sign-in requests for ${state.userName} (Ctrl+C to stop)…`,
  );

  for (;;) {
    const timestamp = nextTimestamp(state);
    const challenges = await call<Challenge[]>(
      `${state.origin}/api/auth/otp/push/devices/${state.deviceId}/challenges`,
      {
        headers: headers(state.tenant, {
          "X-Nexid-Device-Timestamp": String(timestamp),
          "X-Nexid-Device-Signature": signMessage(
            key,
            `challenges\n${state.deviceId}\n${timestamp}`,
          ),
        }),
      },
    );
    for (const c of challenges.filter((c) => !answered.has(c.id))) {
      answered.add(c.id);
      if (c.kind === "ciba") {
        console.log(
          `\n${c.client ?? "An application"} asks for your approval at ${c.organisation}`,
        );
        if (c.bindingMessage)
          console.log(`  Approve only if it shows: "${c.bindingMessage}"`);
        if (c.scopes?.length)
          console.log(`  It asks for: ${c.scopes.join(", ")}`);
      } else {
        console.log(
          `\nSign-in request for ${c.organisation} from ${c.ipAddress ?? "an unknown address"} (${c.userAgent ?? "unknown browser"})`,
        );
      }
      let number: number | null = null;
      let approve: boolean;
      if (c.choices) {
        const answer = (
          await rl.question(
            `Pick the number shown on the sign-in page [${c.choices.join(" / ")}], or "n" to deny: `,
          )
        ).trim();
        approve = answer.toLowerCase() !== "n";
        number = approve ? Number(answer) : null;
      } else {
        approve =
          (await rl.question("Approve? [y/N] ")).trim().toLowerCase() === "y";
      }
      const ts = nextTimestamp(state);
      const message = `respond\n${c.id}\n${state.deviceId}\n${approve ? "approve" : "deny"}\n${number ?? ""}\n${ts}`;
      try {
        await call(
          `${state.origin}/api/auth/otp/push/challenges/${c.id}/respond`,
          {
            method: "POST",
            headers: headers(state.tenant),
            body: JSON.stringify({
              deviceId: state.deviceId,
              approve,
              number,
              timestamp: ts,
              signature: signMessage(key, message),
            }),
          },
        );
        console.log(approve ? "Approved." : "Denied.");
      } catch (error) {
        console.log(
          `Not accepted: ${error instanceof Error ? error.message : error}`,
        );
      }
    }
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
}

const [command, argument] = process.argv.slice(2);
if (command === "activate" && argument) await activate(argument);
else if (command === "watch") await watch();
else {
  console.log(
    'Usage: npm run push -- activate "<nexid-push://activate?…>"   |   npm run push -- watch',
  );
  process.exitCode = 2;
}
