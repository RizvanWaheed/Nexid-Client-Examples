// Enroll, verify and identify a face.
//   NEXID_URL=http://127.0.0.1:8080 NEXID_TOKEN_URL=http://127.0.0.1:8080/connect/token \
//   NEXID_CLIENT_ID=demo NEXID_CLIENT_SECRET=demo npm run example -- face.jpg
import { readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { clientCredentials, Modality, NexidApiError, NexidBiometricsClient, type Capture } from '../src/index.js';

const env = (k: string) => process.env[k] ?? (() => { throw new Error(`set ${k}`); })();

const client = new NexidBiometricsClient({
  baseUrl: env('NEXID_URL'),
  token: clientCredentials({
    tokenUrl: env('NEXID_TOKEN_URL'), clientId: env('NEXID_CLIENT_ID'), clientSecret: env('NEXID_CLIENT_SECRET'),
    scopes: ['biometrics.enroll', 'biometrics.verify', 'biometrics.identify', 'biometrics.admin'],
  }),
});
const face = client.modality(Modality.Face);
const capture: Capture = { images: [{ data: await readFile(process.argv[2]), contentType: 'image/jpeg' }], source: 'Camera' };

const subject = await client.createSubject(`CNIC-${randomUUID().slice(0, 12)}`, 'Demo Subject');
console.log('subject  ', subject.id, subject.externalId);
try {
  const enrolled = await face.enroll(subject.id, capture);
  console.log('enrolled ', enrolled.templateId, 'quality', enrolled.quality);
  const verified = await face.verify(subject.id, capture);
  console.log('verified ', verified.decision, 'score', verified.score, 'threshold', verified.threshold);
  const found = await face.identify(capture, 5);
  console.log('identify ', found.decision, 'candidates', found.candidates.length, 'gallery', found.gallerySize);
  console.log('templates', (await client.subjectTemplates(subject.id)).templates.length);
  const page = await client.listSubjects({ search: subject.externalId, take: 10 });
  console.log('listed   ', page.total);
  const renamed = await client.updateSubject(subject.id, { displayName: 'Demo Subject (renamed)' });
  console.log('renamed  ', renamed.displayName);
} catch (e) {
  if (e instanceof NexidApiError && e.captureRejected) {
    console.error(`capture rejected (${e.code}): ${e.detail}. Ask the subject to retake.`);
    process.exit(2);
  }
  throw e;
}
try {
  await client.findSubject('does-not-exist');
} catch (e) {
  if (e instanceof NexidApiError) console.log('error    ', e.status, e.code);
}
await client.deleteSubject(subject.id);
console.log('deleted  ', subject.id);
